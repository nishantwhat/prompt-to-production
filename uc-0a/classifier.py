import argparse
import csv
import re
from collections import defaultdict

# --- STEP 1: EXTRACT SIGNALS ---
# We avoid direct keyword-to-category mapping. Instead, we map text to abstract "signals".
SIGNAL_PATTERNS = {
    "physical_issue": {
        "surface_damage": r"\b(crack|cracked|subsidence|uneven|broken|damage|damaged|collapse|collapsed|sinking|upturned|tree fall|falling)\b",
        "pothole_presence": r"\b(pothole|potholes|crater)\b",
        "water_accumulation": r"\b(flood|flooded|floods|flooding|waterlogging|waterlogged|stagnant|overflowing water|knee-deep|deep water)\b",
        "blockage": r"\b(block|blocked|clog|clogged|choke|choked|debris)\b",
        "lighting_failure": r"\b(unlit|dark|out|flicker|flickering|spark|sparking|no light|not working)\b",
        "waste_presence": r"\b(garbage|trash|dump|dumped|waste|smell|animal|unclean)\b",
        "noise_disturbance": r"\b(noise|music|loud|drilling|sound|audible|idling)\b",
        "melting": r"\b(melt|melting|melted|sticky)\b",
        "missing_cover": r"\b(missing|open|without cover)\b"
    },
    "environmental_condition": {
        "heat": r"\b(heat|hot|temperature|4[0-9]°|5[0-9]°|heatwave|unbearable)\b",
        "rain": r"\b(rain|rainwater|storm|weather|rainstorm|hrs rain)\b"
    },
    "safety_risk": {
        # These represent signals of risk, separate from priority matching
        "hazard": r"\b(injury|injur|injured|child|children|school|hospital|ambulance|fire|hazard|danger|risk|unsafe|fell|fall|accident|abandoned|lives at risk)\b"
    },
    "infrastructure_type": {
        "road": r"\b(road|street|highway|path|footpath|tiles|surface|bridge|lane|stretch)\b",
        "drainage": r"\b(drain|manhole|sewage|pipe|sewer)\b",
        "lighting": r"\b(light|lights|streetlight|streetlights|pole|lamp)\b",
        "heritage": r"\b(heritage|monument|ancient|historic|old city)\b",
        "public_space": r"\b(park|bench|tree|branch)\b"
    }
}

def extract_signals(text):
    """
    Skill 1: Semantic Extraction
    Extract meaning from description and normalize different phrasings.
    """
    text_lower = text.lower()
    signals = {
        "physical_issue": [],
        "environmental_condition": [],
        "safety_risk": [],
        "infrastructure_type": [],
        "raw_matches": {}
    }
    
    for category, patterns in SIGNAL_PATTERNS.items():
        for signal_name, pattern in patterns.items():
            matches = re.findall(pattern, text_lower)
            if matches:
                signals[category].append(signal_name)
                # Save the first matched keyword for justification generation
                signals["raw_matches"][signal_name] = matches[0]
                
    return signals

# --- STEP 2: MAP TO CATEGORY (SEMANTIC MAPPING) ---
def map_to_categories(signals):
    """
    Skill 2 & 3: Multi-Signal Reasoning & Category Mapping
    Map the combined signals to the allowed taxonomy based on meaning.
    """
    scores = defaultdict(float)
    phys = signals["physical_issue"]
    env = signals["environmental_condition"]
    infra = signals["infrastructure_type"]
    
    # Meaning-based scoring
    if "pothole_presence" in phys:
        scores["Pothole"] += 2.0
        
    if "surface_damage" in phys:
        if "heritage" in infra:
            scores["Heritage Damage"] += 3.0 # "Subsidence near heritage -> Heritage Damage"
        elif "road" in infra or "public_space" in infra:
            scores["Road Damage"] += 2.0
        else:
            scores["Road Damage"] += 1.0

    if "water_accumulation" in phys:
        scores["Flooding"] += 2.0
        
    if "rain" in env and not "water_accumulation" in phys:
        # Rain but no explicitly stated flooding yet - weak signal
        scores["Flooding"] += 0.5
        
    if "blockage" in phys:
        if "drainage" in infra:
            scores["Drain Blockage"] += 2.0
        else:
            scores["Drain Blockage"] += 1.5
            
    if "missing_cover" in phys and "drainage" in infra:
        scores["Drain Blockage"] += 2.0

    if "lighting_failure" in phys or "lighting" in infra:
        if "lighting_failure" in phys and "lighting" in infra:
            scores["Streetlight"] += 2.5
        else:
            scores["Streetlight"] += 1.5
            
    if "waste_presence" in phys:
        scores["Waste"] += 2.0
        
    if "noise_disturbance" in phys:
        scores["Noise"] += 2.0
        
    if "melting" in phys or "heat" in env:
        scores["Heat Hazard"] += 2.0
        
    # Drain Blockage vs Flooding logic
    # If a drain is blocked and it causes flooding, 'Drain Blockage' is the root cause.
    if "blockage" in phys and "water_accumulation" in phys:
        scores["Drain Blockage"] += 0.5

    return scores

# --- STEP 3: HANDLE AMBIGUITY ---
def handle_ambiguity(scores):
    """
    Skill 4: Ambiguity Detection
    Choose best + flag NEEDS_REVIEW if multiple are plausible, or if no strong signal.
    """
    if not scores:
        return "Other", True
        
    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_cat, top_score = sorted_scores[0]
    
    # If no strong signal exists
    if top_score < 1.5:
        return "Other", True
        
    # If multiple categories are plausible (close scores)
    if len(sorted_scores) > 1:
        second_cat, second_score = sorted_scores[1]
        if (top_score - second_score) <= 0.5:
            return top_cat, True
            
    return top_cat, False

# --- STEP 4: ASSIGN PRIORITY ---
def assign_priority(text):
    """
    Skill 5: Priority Detection
    Safety overrides category. Urgent if severe keywords present.
    """
    text_lower = text.lower()
    urgent_keywords = [
        "injury", "child", "school", "hospital", "ambulance", 
        "fire", "hazard", "fell", "collapse", "danger", "risk",
        "abandoned", "lives at risk"
    ]
    
    for kw in urgent_keywords:
        if re.search(r'\b' + kw + r'\b', text_lower):
            return "Urgent"
            
    if re.search(r'(50°|extreme heat)', text_lower):
        return "Urgent"
        
    return "Standard"

# --- STEP 5: GENERATE REASON ---
def generate_reason(category, signals):
    """
    Skill 6: Justification Generation
    Short, factual, grounded in description.
    """
    raw_matches = signals.get("raw_matches", {})
    if not raw_matches:
        return f"Classified as {category} based on general context."
        
    # Deduplicate values
    issues_found = []
    for match in raw_matches.values():
        if match not in issues_found:
            issues_found.append(match)
            
    # Take up to 3 distinct issues for justification
    evidence = ", ".join(issues_found[:3])
    return f"Classified as {category} because of identified issues: {evidence}."

# --- MAIN WORKFLOW ---
def classify_complaint(row):
    description = row.get("description", "")
    complaint_id = row.get("complaint_id", "").strip()

    if not description or not isinstance(description, str):
        return {
            "complaint_id": complaint_id,
            "category": "Other",
            "priority": "Low",
            "reason": "Missing or invalid description.",
            "flag": "NEEDS_REVIEW"
        }

    # Pipeline execution
    signals = extract_signals(description)
    scores = map_to_categories(signals)
    category, needs_review = handle_ambiguity(scores)
    priority = assign_priority(description)
    reason = generate_reason(category, signals)

    return {
        "complaint_id": complaint_id,
        "category": category,
        "priority": priority,
        "reason": reason,
        "flag": "NEEDS_REVIEW" if needs_review else ""
    }

def batch_classify(input_path, output_path):
    results = []

    with open(input_path, newline="", encoding="utf-8") as infile:
        reader = csv.DictReader(infile)
        for row in reader:
            try:
                result = classify_complaint(row)
            except Exception as e:
                result = {
                    "complaint_id": row.get("complaint_id", ""),
                    "category": "Other",
                    "priority": "Low",
                    "reason": f"Processing error: {str(e)}",
                    "flag": "NEEDS_REVIEW"
                }
            results.append(result)

    with open(output_path, "w", newline="", encoding="utf-8") as outfile:
        fieldnames = ["complaint_id", "category", "priority", "reason", "flag"]
        writer = csv.DictWriter(outfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    batch_classify(args.input, args.output)
    print(f"Done. Results written to {args.output}")
