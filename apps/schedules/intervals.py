"""Pure half-open interval arithmetic, in minutes."""
def union(intervals):
    result=[]
    for a,b in sorted(intervals):
        if not 0<=a<b<=1440:
            raise ValueError("Invalid minute interval")
        if result and a<=result[-1][1]:
            result[-1]=(result[-1][0],max(b,result[-1][1]))
        else:
            result.append((a,b))
    return result

def subtract(intervals, blocked):
    output=[]
    for a,b in union(intervals):
        cursor=a
        for c,d in union(blocked):
            if d<=cursor: continue
            if c>=b: break
            if c>cursor: output.append((cursor,min(c,b)))
            cursor=max(cursor,d)
            if cursor>=b: break
        if cursor<b: output.append((cursor,b))
    return output

def intersect(left,right):
    return union([(max(a,c),min(b,d)) for a,b in union(left) for c,d in union(right) if max(a,c)<min(b,d)])

def minutes(intervals):
    return sum(b-a for a,b in union(intervals))


def free_intervals(blocked):
    """Complement of study and personal commitments in a half-open local day."""
    return subtract([(0, 1440)], blocked)
