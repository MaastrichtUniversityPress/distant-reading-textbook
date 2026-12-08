# offer the results as a ZIP download
import base64
import io
import zipfile

import pandas as pd
from IPython.display import display, HTML


def download_results(results):
    if not results:
        print("Nothing to download: no reviews were retrieved in Step 4.")
    else:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, table in results.items():
                archive.writestr(f"{name}_reviews_table.csv", table.to_csv(index=False))
            combined = pd.concat(results.values(), ignore_index=True)
            archive.writestr("all_reviews_table.csv", combined.to_csv(index=False))
        b64 = base64.b64encode(buffer.getvalue()).decode("ascii")
        display(HTML(f'<a download="podcast_reviews.zip" href="data:application/zip;base64,{b64}">'
                     'Download podcast_reviews.zip</a>'))
