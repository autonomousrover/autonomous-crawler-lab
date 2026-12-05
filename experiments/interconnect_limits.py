"""Resolve only the explicitly reviewed physical and functional conductor roles."""
import json
from functools import cache
from pathlib import Path


@cache
def limit_register():
    path=Path(__file__).resolve().parents[1]/"configs/interconnect/operating-envelopes.json"
    data=json.loads(path.read_text())
    envelopes=data["envelopes"]
    for contexts in data["physical_contexts"].values():
        for name in contexts.values():
            if name not in envelopes:raise ValueError(f"Unknown physical envelope {name}")
    for segment,item in data["physical_segments"].items():
        if item["net"] not in data["physical_contexts"].get(item["context"],{}):
            raise ValueError(f"Unassigned physical segment {segment}: {item}")
    for conductors in data["functional_paths"].values():
        for path in conductors.values():
            nets={item.rsplit(" ",1)[1] for item in path["terminals"]}
            if nets!=set(path["segments"]):raise ValueError(f"Unassigned functional terminals: {path}")
            for name in path["segments"].values():
                if name not in envelopes:raise ValueError(f"Unknown functional envelope {name}")
    return data


def envelope(name):
    group=limit_register()["envelopes"][name]
    return {"envelope_id":name,"voltage_limit_v":group["voltage_v"],"current_limit_a":group["current_a"],
            "limit_basis":group["basis"]}


def numeric_limits(net,kind=""):
    name=limit_register()["physical_contexts"].get(kind,{}).get(net)
    if name is None:raise ValueError(f"Unreviewed physical operating envelope for {net} in {kind!r}")
    return envelope(name)


def physical_limits(row):
    if "from_pin" in row:
        segment=f"cut {row['from_pin']} > {row['to_pin']}"
    else:
        segment=f"mate {row['end_a']} > {row['end_b']}"
    supplied={"net":row["net"],"context":row.get("limit_context","")}
    expected=limit_register()["physical_segments"].get(segment)
    if supplied!=expected:
        raise ValueError(f"Unreviewed physical segment {segment}: expected {expected}, found {supplied}")
    return numeric_limits(supplied["net"],supplied["context"])


def path_limits(interface,conductor,nets,pins=()):
    path=limit_register()["functional_paths"].get(interface,{}).get(conductor)
    terminals=[f"{pin} {net}" for pin,net in zip(pins,nets)]
    if path is None or len(pins)!=len(nets) or terminals!=path["terminals"]:
        raise ValueError(f"Unreviewed operating path {interface}/{conductor} with terminals {terminals}")
    return {net:envelope(name) for net,name in path["segments"].items()}
