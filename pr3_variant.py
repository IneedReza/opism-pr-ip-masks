#!/usr/bin/env python3
"""Картка варіанта практичної роботи 3 «Розрахунок підмереж».

Використання:
    python3 pr3_variant.py <ідентифікатор>

Ідентифікатор той самий, що в лабораторних роботах (наприклад, cs-201-24).
Потрібен лише Python 3.8 або новіший, сторонні бібліотеки не використовуються.
"""
import hashlib
import ipaddress as ip
import random
import sys

SALT = "opism-2026-pr3"


def _rng(sid, purpose="variant"):
    h = hashlib.sha256(f"{SALT}:{purpose}:{sid}".encode()).digest()
    return random.Random(int.from_bytes(h[:8], "big"))


def _net_in(r, parent, prefix):
    """Випадкова мережа заданого префікса всередині parent."""
    parent = ip.ip_network(parent)
    count = 2 ** (prefix - parent.prefixlen)
    idx = r.randrange(count)
    size = 2 ** (32 - prefix)
    return ip.ip_network((int(parent.network_address) + idx * size, prefix))


def _host_in(r, net, exclude=()):
    while True:
        a = net.network_address + r.randrange(1, net.num_addresses - 1)
        if a not in exclude:
            return a


def normalize(sid):
    return sid.strip().lower()


def variant(sid):
    sid = normalize(sid)
    r = _rng(sid)
    v = {"id": sid}

    # Завдання 1. Параметри підмережі: межа в 4-му, 3-му і 2-му байті.
    n_a = _net_in(r, r.choice(["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]), r.randint(25, 30))
    n_b = _net_in(r, r.choice(["10.0.0.0/8", "172.16.0.0/12"]), r.randint(17, 23))
    n_c = _net_in(r, "10.0.0.0/8", r.randint(11, 15))
    v["t1"] = [f"{_host_in(r, n)}/{n.prefixlen}" for n in (n_a, n_b, n_c)]

    # Завдання 2. Власна мережа вузла і належність адрес.
    own = _net_in(r, r.choice(["172.16.0.0/12", "192.168.0.0/16"]), r.randint(20, 27))
    gw = own.network_address + 1
    me = _host_in(r, own, exclude=(gw, own.broadcast_address - 1))
    sibling = ip.ip_network((int(own.network_address) ^ own.num_addresses, own.prefixlen))
    rest = [
        _host_in(r, own, exclude=(gw, me, own.broadcast_address - 1)),
        own.broadcast_address,
        own.broadcast_address - 1,
        _host_in(r, sibling),
    ]
    picked = r.sample(rest, 3) + [own.network_address - 1, own.broadcast_address + 1]
    r.shuffle(picked)
    v["t2"] = {"host": f"{me}/{own.prefixlen}", "gw": str(gw), "dst": [str(a) for a in picked]}

    # Завдання 3. Поділ блоку на рівні підмережі.
    p3 = r.choice([22, 23, 24])
    n3 = r.choice([4, 8, 16])
    blk3 = _net_in(r, r.choice(["10.0.0.0/8", "172.16.0.0/12"]), p3)
    k = r.randint(2, n3 - 2)
    v["t3"] = {"block": str(blk3), "parts": n3, "ask": [0, 1, k, n3 - 1]}

    # Завдання 4. Розподіл блоку /23 між підрозділами різного розміру.
    blk4 = _net_in(r, r.choice(["10.0.0.0/8", "172.16.0.0/12"]), 23)
    kb = r.choice([4, 5])
    boundary = 2 ** kb - r.choice([2, 1])  # або впритул, або на одну адресу більше
    depts = [
        ["Розробка", r.randint(70, 240)],
        ["Підтримка", r.randint(30, 120)],
        ["Бухгалтерія", boundary],
        ["Склад", r.randint(5, 28)],
    ]
    r.shuffle(depts)
    v["t4"] = {"block": str(blk4), "depts": depts, "links": ["Канал R1–R2", "Канал R1–R3"]}

    # Завдання 5. Вибір маршруту.
    r16 = _net_in(r, "10.0.0.0/8", 16)
    r20 = _net_in(r, r16, 20)
    r24 = _net_in(r, r20, 24)
    r26 = _net_in(r, r24, 26)
    routes = [
        ("0.0.0.0/0", "R0"),
        (str(r16), "R1"),
        (str(r20), "R2"),
        (str(r24), "R3"),
        (str(r26), "напряму, eth1"),
        ("172.16.0.0/12", "R4"),
    ]
    r.shuffle(routes)

    def outside(inner, outer):
        while True:
            a = _host_in(r, outer)
            if a not in inner:
                return a

    dsts = [
        _host_in(r, r26),
        outside(r26, r24),
        outside(r24, r20),
        outside(r20, r16),
        ip.ip_address(f"172.{r.randint(16, 31)}.{r.randint(0, 255)}.{r.randint(1, 254)}"),
        ip.ip_address(f"172.{r.choice([r.randint(0, 15), r.randint(32, 63)])}.{r.randint(0, 255)}.{r.randint(1, 254)}"),
    ]
    r.shuffle(dsts)
    v["t5"] = {"routes": routes, "dst": [str(a) for a in dsts]}

    # Завдання 6. Конфігурація вузлів офісної мережі.
    p6 = r.choice([24, 25, 26])
    n6 = _net_in(r, "192.168.0.0/16", p6)
    gw6 = n6.network_address + 1
    kinds = r.sample(["gw_outside", "addr_special", "prefix_long", "prefix_short", "duplicate"], 3)
    used = {gw6}

    def fresh(net):
        a = _host_in(r, net, exclude=tuple(used))
        used.add(a)
        return a

    hosts = [("ok", f"{fresh(n6)}/{p6}", str(gw6))]
    lower = ip.ip_network((int(n6.network_address), p6 + 1))
    for kd in kinds:
        if kd == "gw_outside":
            nb = ip.ip_network((int(n6.network_address) ^ n6.num_addresses, p6))
            hosts.append((kd, f"{fresh(n6)}/{p6}", str(nb.network_address + 1)))
        elif kd == "addr_special":
            a = r.choice([n6.network_address, n6.broadcast_address])
            hosts.append((kd, f"{a}/{p6}", str(gw6)))
        elif kd == "prefix_long":
            hosts.append((kd, f"{fresh(lower)}/{p6 + 1}", str(gw6)))
        elif kd == "prefix_short":
            hosts.append((kd, f"{fresh(n6)}/{p6 - 1}", str(gw6)))
        elif kd == "duplicate":
            hosts.append((kd, f"{gw6}/{p6}", str(gw6)))
    r.shuffle(hosts)
    v["t6"] = {"net": str(n6), "gw": str(gw6), "hosts": hosts}
    return v


def card(v):
    out = [f"**Варіант `{v['id']}`**", ""]
    out += ["**Завдання 1**", "", "| № | Адреса |", "|---|---|"]
    out += [f"| 1.{i} | `{a}` |" for i, a in enumerate(v["t1"], 1)]
    t2 = v["t2"]
    out += ["", "**Завдання 2**", "", f"Вузол: `{t2['host']}`, шлюз за замовчуванням `{t2['gw']}`.", "",
            "| № | Адреса одержувача |", "|---|---|"]
    out += [f"| 2.{i} | `{a}` |" for i, a in enumerate(t2["dst"], 1)]
    t3 = v["t3"]
    out += ["", "**Завдання 3**", "", f"Блок `{t3['block']}`. Кількість рівних підмереж: {t3['parts']}.",
            f"Навести підмережі з номерами {', '.join(str(x) for x in t3['ask'])} (нумерація з нуля)."]
    t4 = v["t4"]
    out += ["", "**Завдання 4**", "", f"Блок `{t4['block']}`.", "", "| Підрозділ | Кількість вузлів |", "|---|---|"]
    out += [f"| {n} | {c} |" for n, c in t4["depts"]]
    out += [f"| {n} | 2 |" for n in t4["links"]]
    t5 = v["t5"]
    out += ["", "**Завдання 5**", "", "| Призначення | Наступний вузол |", "|---|---|"]
    out += [f"| `{d}` | {h} |" for d, h in t5["routes"]]
    out += ["", "| № | Адреса одержувача |", "|---|---|"]
    out += [f"| 5.{i} | `{a}` |" for i, a in enumerate(t5["dst"], 1)]
    t6 = v["t6"]
    out += ["", "**Завдання 6**", "", f"Мережа офісу `{t6['net']}`, шлюз `{t6['gw']}`.", "",
            "| Вузол | Адреса | Шлюз |", "|---|---|---|"]
    out += [f"| H{i} | `{a}` | `{g}` |" for i, (_, a, g) in enumerate(t6["hosts"], 1)]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__.strip())
        sys.exit(1)
    print(card(variant(sys.argv[1])), end="")
