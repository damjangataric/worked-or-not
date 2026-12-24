"""The maths behind a result: ranges, before against after, and launch group against comparison group.

Standard library only. Every range is a 95% range. Plain functions on weekly totals, so the tests can check them against
known answers.
"""
import math

Z = 1.959964
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120,
       2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def t95(df):
    """How many standard errors a 95% range takes with few data points."""
    if df < 1:
        return T95[0]
    if df <= 30:
        low = int(df)
        high = min(low + 1, 30)
        return T95[low - 1] + (T95[high - 1] - T95[low - 1]) * (df - low)
    return Z + 2.46 / df


def mean(xs):
    return sum(xs) / len(xs)


def var(xs):
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1) if len(xs) > 1 else 0.0


def wilson(k, n, phi=1.0):
    """Range for a share of k out of n. phi above 1 means the weeks jump around more than chance explains."""
    if n <= 0:
        return 0.0, 1.0
    n_eff, p = n / phi, min(1.0, max(0.0, k / n))
    d = 1 + Z * Z / n_eff
    c = (p + Z * Z / (2 * n_eff)) / d
    h = Z * math.sqrt(p * (1 - p) / n_eff + Z * Z / (4 * n_eff * n_eff)) / d
    return max(0.0, c - h), min(1.0, c + h)


def dispersion(cells):
    """How much more the weeks jump around than chance explains (1 = just chance). `cells` is a list of lists of (k, n)."""
    chi, df = 0.0, 0
    for cell in cells:
        cell = [(k, n) for k, n in cell if n]
        k, n = sum(c[0] for c in cell), sum(c[1] for c in cell)
        p = k / n if n else 0
        if len(cell) < 3 or not 0 < p < 1:
            continue
        chi += sum((a - b * p) ** 2 / (b * p * (1 - p)) for a, b in cell)
        df += len(cell) - 1
    return max(1.0, chi / df) if df else 1.0


def autocorrelation(cells):
    """How much a week looks like the one before it, 0 to 0.6, corrected for short series."""
    top = bottom = 0.0
    n = parts = 0
    for xs in cells:
        if len(xs) < 3:
            continue
        m = mean(xs)
        r = [x - m for x in xs]
        top += sum(a * b for a, b in zip(r, r[1:]))
        bottom += sum(a * a for a in r)
        n += len(xs)
        parts += 1
    if not bottom or n < 8:
        return 0.0
    return min(0.6, max(0.0, top / bottom + parts / n))


def share_change(before, after, phi):
    """(change, variance) of a share, from lists of (k, n)."""
    out, v = [], 0.0
    for cell in (before, after):
        k, n = sum(c[0] for c in cell), sum(c[1] for c in cell)
        p = k / n
        # half a case more on each side keeps the variance above zero at 0% and 100%
        q = (k + 0.5) / (n + 1)
        out.append(p)
        v += phi * q * (1 - q) / n
    return out[1] - out[0], v


def level_change(before, after, rho=0.0):
    """(change, variance, degrees of freedom) of a mean, from lists of weekly values."""
    grow = (1 + rho) / (1 - rho)
    a, b = var(before) * grow / len(before), var(after) * grow / len(after)
    v = a + b
    if v <= 0:
        return mean(after) - mean(before), 0.0, 1.0
    df = v * v / ((a * a / (len(before) - 1) if len(before) > 1 else 0) + (b * b / (len(after) - 1) if len(after) > 1 else 0) or 1e-30)
    return mean(after) - mean(before), v, max(1.0, df / grow)


def area_noise(changes):
    """How much areas drift apart by themselves, as a variance. `changes` is a list of (change, variance) per comparison area."""
    if len(changes) < 3:
        return 0.0
    return max(0.0, var([c for c, _ in changes]) - mean([v for _, v in changes]))
