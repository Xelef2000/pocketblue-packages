"""Final class-transition gates after direct/history evidence evaluation."""


def apply_candidate(result, target, current, *, area, area_range, age, mode,
                    strength, strength_limit, age_limit, posture, maximum_area):
    if result&255 != 1:
        return False,'evidence'
    if not area_range[0] <= area <= area_range[1]:
        return False,'area'
    if target==1 and current==4 and age>1 and area <= (10,4)[mode]:
        return False,'4-to-1'
    if target==1 and current==0 and age>1 and area <= 13:
        return False,'0-to-1'
    if current==4 and target==3 and strength < strength_limit and age < age_limit:
        return False,'4-to-3'
    if posture==1 and target==0 and current==4 and maximum_area<3:
        return False,'posture'
    return True,'accepted'
