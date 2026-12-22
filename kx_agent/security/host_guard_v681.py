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
