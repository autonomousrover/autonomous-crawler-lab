"""Reviewed conductor operating envelopes shared by the model, wire tables and native run."""
import json
from functools import cache
from pathlib import Path


@cache
def limit_register():
    path=Path(__file__).resolve().parents[1]/"configs/interconnect/operating-envelopes.json"
    data=json.loads(path.read_text())
    nets={}
    roles={}
    for group in data["net_groups"]:
        for net in group["nets"]:
            if net in nets:raise ValueError(f"Duplicate net operating envelope: {net}")
            nets[net]=group
    for group in data["role_overrides"]:
        for kind in group["contexts"]:
            for net in group["nets"]:
                if net!="GND" and net not in nets:raise ValueError(f"Unknown override net: {net}")
                if (net,kind) in roles:raise ValueError(f"Duplicate role operating envelope: {net} {kind}")
                roles[net,kind]=group
    return nets,roles,data["reviewed_functional_paths"]


def numeric_limits(net,kind=""):
    nets,roles,_=limit_register()
    group=roles.get((net,kind),nets.get(net))
    if group is None:raise ValueError(f"Unreviewed operating envelope for {net} in {kind}")
    return {"voltage_limit_v":group["voltage_v"],"current_limit_a":group["current_a"],"limit_basis":group["basis"]}


def path_limits(interface,conductor,nets):
    _,roles,paths=limit_register()
    actual=list(dict.fromkeys(nets))
    expected=paths.get(interface,{}).get(conductor)
    if actual!=expected:
        raise ValueError(f"Unreviewed operating path {interface}/{conductor}: expected {expected}, found {actual}")
    specific=f"{interface}/{conductor}"
    return [numeric_limits(net,specific if (net,specific) in roles else interface) for net in actual]
