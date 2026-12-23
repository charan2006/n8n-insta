"""Explicitly opt into a new, original cast before any role or dialogue changes."""
import json

import ensemble


# Stable identities across episodes, even when speaker order changes.
NAMES = ("Elwin Cora Pip Rillo Neris Umbra Elya Solvi Fenro Mica Naro Iria "
         "Daven Lumi Vanto Olin Suri Calyx Kivo Yara Mevi Varo Lumo Tamar Nilo "
         "Elva Oryn Brinn Sova Iven Nevi Wrenna Tovan Asri Runi Eldin Lyri "
         "Tevan Amri Zevi Kora Fenn Auri Selin Noma Kestel Vina Zani").split()
COLORS=("teal","pink","violet","green","orange","cyan","amber","blue","silver","red")
DESIGNS=("guardian, helmet","scout, wing collar","navigator, heavy coat and goggles","oracle, flowing cape")
ROLES = {name:(NAMES[i],COLORS[(i//4+i)%len(COLORS)]+" "+DESIGNS[i%4])
         for i,name in enumerate(ensemble.ALIASES)}
ROLES.update({"Iron Man":("Elwin","male blue wizard"),"Doctor Doom":("Cora","female brown owl"),
              "Spider-Man":("Pip","orange robot")})


def propose(entries,missing):
    """Freeze the mapping displayed to the owner, avoiding other cast names."""
    used={n.casefold() for row in entries if "params" in row
          for n in json.loads(row["params"]["script"])["cast"]}
    mapping={}
    for name in missing:
        new,desc=ROLES[name]
        while new.casefold() in used:
            new+="a"
        used.add(new.casefold())
        mapping[name]=[new,desc]
    return mapping


def explanation(mapping):
    roles="\n".join(f"{old} → {new} ({desc})" for old,(new,desc) in mapping.items())
    return ("These characters are unavailable. You can use an original cast instead:\n"+roles+
            "\n\nThis replaces their designs and names in titles, dialogue, subtitles and directions. "
            "Timing and style stay the same. No uploads required.")


def adapt(params,mapping):
    """Only called on the original-cast action for the exact preview message."""
    item=json.loads(params["script"])
    changes={old:pair for old,pair in mapping.items() if old in item["cast"]}
    if not changes:
        return params
    def text(value):
        if not value:
            return value
        def replace(match):
            role=ensemble.canonical(match[0])
            return changes[role][0] if role in changes else match[0]
        return ensemble.KNOWN.sub(replace,value.replace("‑","-"))
    def role(name):
        return changes[name][0] if name in changes else name
    item["title"]=text(item["title"])
    item["cast"]={role(n):changes[n][1] if n in changes else text(desc)
                  for n,desc in item["cast"].items()}
    item["lines"]=[[role(n),text(line),text(sub)] for n,line,sub in item["lines"]]
    item["addresses"]=[role(n) for n in item["addresses"]]
    item["directions"]=[dict(d,text=text(d["text"])) for d in item["directions"]]
    return dict(params,topic=f"Part {item['part']} · {item['title']}",script=json.dumps(item,ensure_ascii=False))
