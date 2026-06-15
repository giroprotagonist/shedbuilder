"""Lumber cut list extraction and bin packing."""

from __future__ import annotations

# Visual / finish elements from geometry.py (box or quad/triangle meshes, not lumber cuts).
_SKIP_CATS = frozenset({
    "Siding",
    "Soffit",
    "Roof Shingles",
    "Door Panel",
    "Window Panel",
    "Bed Frame",
    "Bed Mattress",
    "Pillows",
    "Nightstand",
    "Decor",
    "Fascia Trim",
    "Floor Plate",
    "Foundation Bolts",
})

_SKIP_NAMES = frozenset({
    "Subfloor Deck",
    "Concrete Pad",
    "Concrete Pad (Shed Base)",
    "Concrete Pad (Apron Porch)",
    "Anchor Bolt (J-Bolt)",
})

_LUMBER_SIZES = frozenset({"2x4", "2x4 PT", "2x6", "4x4"})


def _is_lumber_box_element(el: dict) -> bool:
    """True when element is a dimensional lumber member suitable for cut-list packing."""
    if el.get("cat") in _SKIP_CATS:
        return False
    name = el.get("name", "")
    if name in _SKIP_NAMES or name.startswith("Concrete Pad"):
        return False
    if el.get("type") in ("quad", "triangle"):
        return False
    if not all(k in el for k in ("dx", "dy", "dz")):
        return False
    return el.get("size") in _LUMBER_SIZES


def get_raw_cut_list(elements, roof_style: str = "Lean-To"):
    cut_list = []
    for el in elements:
        if not _is_lumber_box_element(el):
            continue

        # Determine actual cut length from dimensions
        if "Rafter" in el["name"]:
            length = el["dx"] if roof_style == "Gable" else el["dy"]
        elif "Rim Joist" in el["name"] or ("Plate" in el["name"] and el["dy"] > el["dx"]):
            length = el["dy"]
        elif "Plate" in el["name"] or "Header" in el["name"] or el["dx"] > el["dy"]:
            length = el["dx"]
        else:
            length = el["dz"]
            
        cut_list.append({
            "name": el["name"],
            "cat": el["cat"],
            "size": el["size"],
            "length_in": round(length, 2)
        })
    return cut_list


def run_bin_packing(cut_list, stock_options, price_map, kerf=0.125):
    grouped_cuts = {}
    for cut in cut_list:
        size = cut["size"]
        if size not in grouped_cuts:
            grouped_cuts[size] = []
        grouped_cuts[size].append(cut["length_in"])
        
    optimization_results = {}
    
    for size, cuts in grouped_cuts.items():
        if size not in stock_options:
            continue
        
        sorted_cuts = sorted(cuts, reverse=True)
        available_stocks = sorted(stock_options[size], key=lambda x: x["len_in"])
        
        bins = []
        for cut in sorted_cuts:
            placed = False
            for b in bins:
                if b["remaining"] >= cut + kerf:
                    b["used"].append(cut)
                    b["remaining"] -= (cut + kerf)
                    placed = True
                    break
            
            if not placed:
                chosen_stock = None
                for stock in available_stocks:
                    if stock["len_in"] >= cut:
                        chosen_stock = stock
                        break
                if not chosen_stock:
                    chosen_stock = available_stocks[-1]
                    
                bins.append({
                    "stock_len_ft": chosen_stock["len_ft"],
                    "stock_len_in": chosen_stock["len_in"],
                    "used": [cut],
                    "remaining": chosen_stock["len_in"] - cut,
                    "price": chosen_stock["price"]
                })
                
        optimization_results[size] = bins
        
    return optimization_results

