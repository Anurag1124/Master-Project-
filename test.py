

import pandas as pd

df = pd.read_csv("https://metabase.srfc.tech/public/question/24b1e1bc-a8e6-46b4-9b0c-ff3b944c60ed.csv")

print(df.columns.tolist())
print(df.head())