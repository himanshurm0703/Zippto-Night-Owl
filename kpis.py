import pandas as pd


def metrics(frame):
    buyers = frame.buyer.value_counts()
    return pd.Series(
        {
            "Orders": len(frame),
            "GMV": frame.gmv.sum(),
            "AOV": frame.gmv.mean(),
            "CM / order": frame.cm.mean(),
            "Repeat %": 100 * (buyers >= 2).mean(),
            "On time %": 100 * frame.ontime.mean(),
            "Total CM": frame.cm.sum(),
        }
    )
