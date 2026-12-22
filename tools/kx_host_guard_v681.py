#!/usr/bin/python3
"""Exact, read-only contract for the dedicated V6.8.1 host INPUT guard.

The same parser is packaged with Agent and independent Diag; it validates live
iptables-nft tables, not a marker file or a Docker forwarding chain.
"""
import shlex

CHAIN = "KX-HOST-V681"
BACKEND = "kx-iptables-nft-v681"
FILTER = ("-w", "5", "-t", "filter")
BINARIES = ("/usr/sbin/iptables", "/usr/sbin/ip6tables")
TCP = frozenset((22, 80, 443))
UDP = frozenset((443,))

def rules(v6=False):
    return [
        ("-i", "lo", "-j", "ACCEPT"),
        ("-m", "conntrack", "--ctstate", "RELATED,ESTABLISHED", "-j", "ACCEPT"),
        ("-p", "ipv6-icmp" if v6 else "icmp", "-j", "ACCEPT"),
        *(("-p", "tcp", "-m", "tcp", "--dport", str(p), "-j", "ACCEPT") for p in sorted(TCP)),
        *(("-p", "udp", "-m", "udp", "--dport", str(p), "-j", "ACCEPT") for p in sorted(UDP)),
        ("-p", "udp", "-m", "udp", "--sport", "547" if v6 else "67", "--dport", "546" if v6 else "68", "-j", "ACCEPT"),
        ("-j", "DROP"),
    ]

def normalized(args):
    a=list(args)
    if "-p" in a:
        i=a.index("-p")+1
        if i<len(a) and a[i] in ("icmpv6","ipv6-icmp","58"): a[i]="ipv6-icmp"
    if "--ctstate" in a:
        i=a.index("--ctstate")+1
        if i<len(a): a[i]=",".join(sorted(a[i].split(",")))
    return tuple(a)

def parse_family(text, v6=False):
    """No policy inference from Docker FORWARD or default INPUT ACCEPT."""
    try:
        rows=[shlex.split(line) for line in text.splitlines() if line.strip()]
        # iptables -S with the whole filter table: require explicit policy,
        # exact custom chain, exact sole INPUT jump and every rule in order.
        policies=[r for r in rows if r[:2]==["-P","INPUT"]]
        inputs=[r for r in rows if r[:2]==["-A","INPUT"]]
        definitions=[r for r in rows if r[:2]==["-N",CHAIN]]
        observed=[normalized(r[2:]) for r in rows if r[:2]==["-A",CHAIN]]
        other_refs=[r for r in rows if r[:1]==["-A"] and r[:2]!=["-A","INPUT"] and
                    any(r[i] in ("-j","--jump","-g","--goto") and r[i+1]==CHAIN for i in range(len(r)-1))]
        ok=(policies==[["-P","INPUT","ACCEPT"]] and inputs==[["-A","INPUT","-j",CHAIN]]
            and definitions==[["-N",CHAIN]] and not other_refs
            and observed==[normalized(rule) for rule in rules(v6)])
        return ok,{"input_policy":policies[0][-1] if len(policies)==1 else None,
                   "input_jumps":len(inputs),"guard_rules":len(observed),"expected_rules":len(rules(v6)),
                   "guard_complete":ok}
    except (IndexError,ValueError,TypeError):
        return False,{"guard_complete":False,"reason":"invalid rules output"}

def verify_pair(ip4,ip6):
    a,da=parse_family(ip4,False); b,db=parse_family(ip6,True)
    return a and b,{"backend":BACKEND,"active":a and b,"ipv4":da,"ipv6":db}

# This body is concatenated after guard_contract.py for the root-owned executable.
try:
    import fcntl
except ImportError:  # Windows: parser/inventory tests only; never execute host maintenance.
    fcntl=None
import ipaddress
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import uuid
from contextlib import contextmanager

SERVICE="kx-host-guard-v681.service"
ROLLBACK="kx-host-guard-v681-rollback"
SCRIPT="/usr/local/sbin/kx-host-guard-v681"
PENDING=Path("/run/kx-host-guard-v681.pending")
LOCK=Path("/run/kx-host-guard-v681.lock")

def must(ok,msg):
    if not ok: raise RuntimeError(msg)

def command(argv,check=True,timeout=40):
    p=subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                     text=True,encoding="utf-8",errors="replace",timeout=timeout,env={**os.environ,"LC_ALL":"C"})
    if check and p.returncode:
        raise RuntimeError("Command failed: "+str(argv)+" : "+p.stderr[-500:])
    return p

def fw(binary,*args,check=True):
    return command([binary,*FILTER,*args],check=check)

def texts():
    return tuple(fw(binary,"-S").stdout for binary in BINARIES)

def trusted_tool(raw):
    p=Path(raw)
    must(p.exists(),"Required tool missing: "+raw)
    for x in {p,*p.parents,p.resolve(),*p.resolve().parents}:
        st=x.lstat()
        must(st.st_uid==0 and (stat.S_ISLNK(st.st_mode) or not st.st_mode&0o022),"Unprotected tool path: "+str(x))
    must(p.resolve().is_file(),"Expected executable: "+raw)

def backend():
    for binary in BINARIES:
        trusted_tool(binary)
        must("(nf_tables)" in command([binary,"--version"]).stdout,"iptables-nft required: "+binary)

def baseline(text):
    rows=[shlex.split(l) for l in text.splitlines() if l.strip()]
    return ([r for r in rows if r[:2]==["-P","INPUT"]]==[["-P","INPUT","ACCEPT"]]
        and not any(r[:2] in (["-A","INPUT"],["-N",CHAIN],["-A",CHAIN]) for r in rows)
        and not any(r[:1]==["-A"] and any(r[i] in ("-j","--jump","-g","--goto") and r[i+1]==CHAIN for i in range(len(r)-1)) for r in rows))

def loopback(addr):
    try:
        value=ipaddress.ip_address(addr.strip("[]").split("%",1)[0])
        return value.is_loopback or (getattr(value,"ipv4_mapped",None) is not None and value.ipv4_mapped.is_loopback)
    except ValueError:
        return False

def allowed(proto,port,host_binding=True):
    return proto=="tcp" and port in TCP or proto=="udp" and (port in UDP or (host_binding and port in (68,546)))

def sockets(raw):
    out=[]
    for line in raw.splitlines():
        p=line.split()
        if not p: continue
        must(len(p)>=6 and p[0] in ("tcp","udp"),"Unexpected ss format")
        addr,port=p[4].rsplit(":",1)
        must(port.isdecimal(),"Unexpected socket port")
        if not loopback(addr):
            out.append({"protocol":p[0],"port":int(port),"loopback":False})
    return out

def publications(raw):
    out=[]
    for line in raw.splitlines():
        d=json.loads(line)
        if d is None: continue
        must(isinstance(d,dict),"Invalid Docker port inventory")
        for endpoint,binds in d.items():
            if binds is None: continue
            proto=endpoint.rsplit("/",1)[1]
            must(isinstance(binds,list),"Invalid Docker port binding")
            for b in binds:
                ip,port=b.get("HostIp",""),str(b.get("HostPort",""))
                must(port.isdecimal(),"Invalid Docker host port")
                if not loopback(ip):
                    out.append({"protocol":proto,"port":int(port),"loopback":False})
    return out

def running():
    ids=command(["/usr/bin/docker","ps","-q"]).stdout.split()
    must(bool(ids),"No live Docker containers; unexpected production state")
    data=command(["/usr/bin/docker","inspect","--format","{{.Id}}|{{.Image}}|{{.State.StartedAt}}",*ids]).stdout.splitlines()
    must(len(data)==len(ids),"Container inventory changed")
    return sorted(data)

def inventory():
    ls=sockets(command(["/usr/bin/ss","-H","-lntu"]).stdout)
    ids=command(["/usr/bin/docker","ps","-q"]).stdout.split()
    must(bool(ids),"No live Docker containers")
    ports=publications(command(["/usr/bin/docker","inspect","--format","{{json .NetworkSettings.Ports}}",*ids]).stdout)
    unknown=[{"origin":"host",**r} for r in ls if not allowed(r["protocol"],r["port"])]
    unknown.extend({"origin":"docker",**r} for r in ports if not allowed(r["protocol"],r["port"],False))
    must(any(r["protocol"]=="tcp" and r["port"]==22 for r in ls),"SSH listener 22 not confirmed")
    out={"host_listeners":ls,"docker_publications":ports,"unknown":unknown,"running_count":len(ids)}
    print(json.dumps(out),flush=True)
    must(not unknown,"Unapproved listening/published ports; no firewall change: "+json.dumps(unknown))
    return out

def native_input_compatible():
    trusted_tool("/usr/sbin/nft")
    data=json.loads(command(["/usr/sbin/nft","-j","list","ruleset"]).stdout)
    for row in data.get("nftables",[]):
        c=row.get("chain") or {}
        if c.get("hook")=="input":
            must(c.get("family") in ("ip","ip6") and c.get("table")=="filter" and c.get("name")=="INPUT",
                 "Independent nft input chain exists; no automatic firewall change")

def remove_owned():
    # Only the dedicated jump and dedicated chain are touched. Never flush the
    # built-in INPUT, FORWARD, any Docker table, or a ruleset.
    errors=[]
    for binary in BINARIES:
        try:
            text=fw(binary,"-S").stdout
            lines=text.splitlines()
            jump="-A INPUT -j "+CHAIN
            if jump in lines:
                for _ in range(lines.count(jump)):
                    fw(binary,"-D","INPUT","-j",CHAIN)
            if "-N "+CHAIN in lines:
                fw(binary,"-F",CHAIN)
                fw(binary,"-X",CHAIN)
        except Exception as exc:
            errors.append(str(exc))
    must(not errors,"Rollback incomplete: "+"; ".join(errors))
    must(all(("-N "+CHAIN) not in t.splitlines() and ("-A INPUT -j "+CHAIN) not in t.splitlines() for t in texts()),"Rollback left dedicated rules")

def apply():
    backend()
    data=texts()
    if verify_pair(*data)[0]: return
    native_input_compatible()
    must(all(baseline(t) for t in data),"INPUT already configured or conflicting chain; refuse to replace it")
    created=[]
    try:
        for index,binary in enumerate(BINARIES):
            fw(binary,"-N",CHAIN); created.append(binary)
            for rule in rules(index==1): fw(binary,"-A",CHAIN,*rule)
        # Chains are complete before either is linked.
        for binary in BINARIES: fw(binary,"-I","INPUT","1","-j",CHAIN)
        must(verify_pair(*texts())[0],"Live IPv4/IPv6 rules differ from contract")
    except BaseException:
        if created: remove_owned()
        raise

def active(unit):
    return command(["/usr/bin/systemctl","is-active","--quiet",unit],check=False).returncode==0

def enabled():
    return command(["/usr/bin/systemctl","is-enabled","--quiet",SERVICE],check=False).returncode==0

@contextmanager
def locked():
    fd=os.open(LOCK,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"r+") as f:
        st=os.fstat(f.fileno())
        must(st.st_uid==0 and stat.S_ISREG(st.st_mode) and not st.st_mode&0o077,"Unsafe transaction lock")
        fcntl.flock(f,fcntl.LOCK_EX)
        yield

def pending():
    if not PENDING.exists() and not PENDING.is_symlink(): return None
    st=PENDING.lstat()
    must(stat.S_ISREG(st.st_mode) and st.st_uid==0 and not st.st_mode&0o077,"Unsafe pending transaction")
    return json.loads(PENDING.read_text())

def begin():
    # This lock serializes provision/commit/rollback; no external command holds
    # it while starting a service that needs the same lock.
    backend(); native_input_compatible()
    if verify_pair(*texts())[0]:
        must(enabled() and active(SERVICE) and pending() is None,"Existing guard is not a committed persistent installation")
        inventory()
        return {"status":"already","active":True}
    must(not PENDING.exists() and not PENDING.is_symlink() and not active(ROLLBACK+".timer"),"Previous rollback still pending")
    must(not enabled() and not active(SERVICE),"Guard service active unexpectedly")
    must(all(baseline(t) for t in texts()),"INPUT rules already present; manual review")
    inventory()
    tx={"token":uuid.uuid4().hex,"running":running()}
    fd=os.open(PENDING,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"w") as f: json.dump(tx,f)
    try:
        command(["/usr/bin/systemd-run","--unit="+ROLLBACK,"--on-active=180s","--timer-property=AccuracySec=1s",
                 "--property=Type=oneshot",SCRIPT,"rollback",tx["token"]])
        must(active(ROLLBACK+".timer"),"Rollback timer was not armed")
    except BaseException:
        PENDING.unlink(missing_ok=True)
        raise
    return {"status":"armed","token":tx["token"],"rollback_seconds":180}

def rollback(token):
    tx=pending()
    if not tx or tx["token"]!=token: return {"status":"no-pending-transaction"}
    # If interrupted during commit, remove boot enablement before network rules.
    command(["/usr/bin/systemctl","disable",SERVICE],check=False)
    command(["/usr/bin/systemctl","stop","--no-block",SERVICE],check=False)
    remove_owned()
    must(not enabled(),"Guard still enabled after rollback")
    PENDING.unlink()
    return {"status":"rolled-back"}

def commit(token):
    tx=pending()
    must(tx and tx["token"]==token and active(ROLLBACK+".timer"),"Rollback timer expired or token mismatch")
    must(active(SERVICE) and verify_pair(*texts())[0],"Live host guard not confirmed")
    must(running()==tx["running"],"Running containers or image identities changed")
    command(["/usr/bin/systemctl","enable",SERVICE])
    must(enabled(),"Guard boot enablement not confirmed")
    # This is the transaction commit point after fresh external client probes.
    # An already-dispatched rollback waits for the lock and sees no pending token.
    PENDING.unlink()
    command(["/usr/bin/systemctl","stop",ROLLBACK+".timer"],check=False)
    return {"status":"committed","active":True,"persistent":True,"containers_unchanged":True}

def main():
    must(fcntl is not None and hasattr(os,"geteuid") and os.geteuid()==0,"Root-only Linux host maintenance")
    mode=sys.argv[1]
    with locked():
        if mode=="apply":
            must(enabled() or (pending() is not None and active(ROLLBACK+".timer")),"No authorized firewall transaction")
            apply(); result={"status":"applied"}
        elif mode=="preflight":
            backend(); native_input_compatible()
            ok=verify_pair(*texts())[0]
            must(ok or all(baseline(t) for t in texts()),"Existing INPUT policy requires manual review")
            inventory(); result={"status":"preflight-ok"}
        elif mode=="begin": result=begin()
        elif mode=="commit": result=commit(sys.argv[2])
        elif mode=="rollback": result=rollback(sys.argv[2])
        elif mode=="check":
            ok,detail=verify_pair(*texts()); result={"active":ok,"persistent":enabled(),"detail":detail}
        else: raise RuntimeError("Unknown maintenance mode")
    print(json.dumps(result),flush=True)

if __name__=="__main__": main()
