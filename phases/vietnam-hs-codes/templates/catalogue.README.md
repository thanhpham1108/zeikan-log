# Vietnam HS Codes · source catalogue

This offline candidate contains 37 public attachment references only. It identifies 18 DOC/PDF pairs for Vietnam Ministry of Finance Circular 31/2022/TT-BTC and the signed Circular 72/2022/TT-BTC PDF. It supports provenance checks for the 2022 edition. It contains **zero commodity rows**, descriptions, notes or tariff rates. It cannot be used for classification or training.

One configuration, `sources`, one `reference` split. Public facts and locally computed hashes only. Coverage is limited to files used in the project as of 20 December 2026. A matching hash checks byte identity, not authenticity or current legal effect. A missing date is unknown. Links may change. No upstream licence or official endorsement is implied. No open licence is assigned. Approval is required before publication.

Cite Vietnam HS Codes source catalogue v1.0.0 and the [Gazette entry](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm) or [suspension notice](https://vanban.chinhphu.vn/?docid=206962&pageid=27160). Check for revised texts before reuse.

```python
from datasets import load_dataset
from pathlib import Path
data = load_dataset(str(Path.cwd()), name="sources", split="reference")
print(data[0]["source_id"], len(data))
```

## Fields
