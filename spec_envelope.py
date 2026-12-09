import pandas as pd

def constant_limits(x):
    """Visual envelope for one product and parameter, preserving row specifications."""
    x = x.copy()
    for col, agg in [('STD Min', 'min'), ('STD Max', 'max')]:
        values = pd.to_numeric(x[col], errors='coerce')
        x['Original ' + col] = values
        x[col] = getattr(values, agg)()
    return x
