"""InternDN matching v2. All component scores are on a 0–100 scale."""
import re
import unicodedata


def skill_score(levels, requirements):
    if not requirements or not levels:
        return None
    weighted = total = 0
    for skill, minimum, required in requirements:
        level = levels.get(skill, 0)
        if not 1 <= minimum <= 5 or not 0 <= level <= 5:
            raise ValueError("Invalid skill level")
        weight = 2 if required else 1
        weighted += weight * min(level / minimum, 1)
        total += weight
    return 100 * weighted / total


def schedule_score(weeks):
    if not weeks: return None
    if any(a<0 or r<0 for a,r in weeks): raise ValueError("Negative minutes")
    required=sum(r for a,r in weeks)
    return 100*sum(min(a,r) for a,r in weeks)/required if required else None


def normalize(value):
    return " ".join(str(value).casefold().split())


def location_matches(wanted, actual):
    def parts(value):
        text = unicodedata.normalize("NFD", normalize(value or "").replace("đ", "d"))
        text = "".join(ch for ch in text if not unicodedata.combining(ch))
        chunks = re.split(r"[,;/–-]", text)
        return {re.sub(r"^(?:quan|huyen|phuong|thanh pho|tp|q|p)\.?\s+", "", part.strip())
                for part in chunks if part.strip()}
    wanted_parts, actual_parts = parts(wanted), parts(actual)
    return bool(wanted_parts) and wanted_parts <= actual_parts


def preference_score(preferences, opportunity):
    weights = {"position": 50, "mode": 30, "location": 20}
    scores = []
    for pref in preferences:
        declared = [k for k in weights if pref.get(k) not in (None, "")]
        if not declared:
            continue
        def matches(key):
            if key == "location":
                return location_matches(pref[key], opportunity.get(key))
            return normalize(pref[key]) == normalize(opportunity.get(key))
        earned = sum(weights[k] for k in declared if matches(k))
        scores.append(earned)  # Undeclared criteria do not earn points.
    return max(scores, default=None)


def combine(skill, schedule, preference, eligible, *, missing_required=False,
            mandatory_conflict=False, no_overlap=None, has_requirements=True):
    parts = [(schedule, 40), (preference, 20)]
    if has_requirements:
        parts.append((skill, 40))
    if any(value is None for value, _ in parts):
        return dict(total_score=None, status="INCOMPLETE", eligible=False,
                    label="Chưa thể đánh giá", cap_reason="")
    if any(not 0 <= value <= 100 for value, _ in parts):
        raise ValueError("Invalid score")
    raw = sum(value * weight for value, weight in parts) / sum(weight for _, weight in parts)
    if no_overlap is None:
        no_overlap = schedule == 0
    cap, reason = 100, ""
    if no_overlap:
        cap, reason = 0, "Không có giờ rảnh trùng với ca tiếp nhận."
    elif mandatory_conflict:
        cap, reason = 49, "Trùng ca bắt buộc hoặc vượt giới hạn giờ bắt buộc."
    elif schedule < 50:
        cap, reason = 49, "Đáp ứng dưới 50% số giờ yêu cầu."
    elif schedule < 80:
        cap, reason = 69, "Đáp ứng dưới 80% số giờ yêu cầu."
    elif missing_required:
        cap, reason = 69, "Chưa đạt kỹ năng bắt buộc."
    score = round(min(raw, cap), 1)
    bands = [(90, "VERY_HIGH", "Rất phù hợp"), (75, "HIGH", "Phù hợp"),
             (60, "MEDIUM", "Khá phù hợp"), (40, "LOW", "Ít phù hợp"),
             (0, "VERY_LOW", "Không phù hợp")]
    status, label = next((code, name) for threshold, code, name in bands if score >= threshold)
    return dict(total_score=score, status=status, label=label,
                eligible=bool(eligible and not missing_required and cap == 100),
                cap_reason=f"{reason} Điểm tối đa {cap}%." if reason else "")
