"""Shorten the Spark `message` column into `message_short` (digits are kept).

Steps for every message:
  1. lowercase
  2. regex filtering: symbols -> space; dots kept only inside numbers (4.1, 10.10.34.13)
  3. split into words
  4. remove stop words (but keep: not, no, nor, after, before, without)
  5. lemmatize (WordNet): failed -> fail, retries -> retry, blocks -> block
  6. join back with single spaces

Run (from the logpulse folder):  uv run python shorten_messages.py
In:  data/clean/spark_clean.parquet          (made by clean_spark.py)
Out: data/clean/spark_short.parquet  (all columns + message_short)
     data/clean/spark_short.csv      (same, but only message_short, no original message)
"""
import shutil
import time
from pathlib import Path

import nltk
import polars as pl

IN = Path("data/clean/spark_clean.parquet")
OUT = Path("data/clean/spark_short.parquet")
PARTS = Path("data/clean/_short_parts")
BATCH = 3_000_000

KEEP = {"not", "no", "nor", "after", "before", "without"}    # stop words that change the meaning
DONT_LEMMATIZE = {"data", "yarn", "spark", "status", "ms", "gb", "kb", "mb"}


def load_nltk():
    for pkg in ("stopwords", "wordnet", "omw-1.4"):
        nltk.download(pkg, quiet=True)
    from nltk.corpus import stopwords
    from nltk.stem import WordNetLemmatizer
    return sorted(set(stopwords.words("english")) - KEEP), WordNetLemmatizer()


def to_words(col: pl.Expr, stop: list[str]) -> pl.Expr:
    """Steps 1-4: lowercase, regex filter, split, drop stop words."""
    text = (col.str.to_lowercase()                                  # 1. lowercase
               .str.replace_all(r"[^a-z0-9.]+", " ")                # 2. symbols -> space (keeps digits)
               .str.replace_all(r"([a-z])\.", "$1 ")                #    dot after a letter -> space
               .str.replace_all(r"\.([a-z])", " $1")                #    dot before a letter -> space
               .str.replace_all(r"(^|\s)\.+|\.+(\s|$)", " ")        #    loose dots -> space
               .str.strip_chars())
    return (text.str.split(" ")                                     # 3. split
                .list.eval(pl.element().filter((pl.element() != "")
                                               & ~pl.element().is_in(stop))))   # 4. stop words


def lemma_map(words: pl.Series, lem, known: dict) -> dict:
    """Step 5: base form for each new word (only real words, length > 3)."""
    for w in words.unique().to_list():
        if w in known:
            continue
        if not w.isalpha() or len(w) <= 3 or w in DONT_LEMMATIZE:
            known[w] = w
            continue
        v = lem.lemmatize(w, "v")
        known[w] = v if v != w else lem.lemmatize(w, "n")
    return known


def main():
    t0 = time.time()
    stop, lem = load_nltk()
    total = pl.scan_parquet(IN).select(pl.len()).collect().item()
    shutil.rmtree(PARTS, ignore_errors=True)
    PARTS.mkdir(parents=True)
    lemmas: dict[str, str] = {}

    for i, start in enumerate(range(0, total, BATCH)):
        df = pl.scan_parquet(IN).slice(start, BATCH).collect()
        df = df.with_columns(to_words(pl.col("message"), stop).alias("_w"))
        lemma_map(df["_w"].explode().drop_nulls(), lem, lemmas)
        df = (df.with_columns(pl.col("_w").list.eval(pl.element().replace(lemmas))   # 5. lemmatize
                                .list.join(" ").alias("message_short"))              # 6. join
                .drop("_w"))
        df.write_parquet(PARTS / f"part_{i:03d}.parquet")
        print(f"  {min(start + BATCH, total):,} / {total:,} rows  ({len(lemmas):,} different words so far)")

    cols = ["app_id", "attempt", "container_no", "timestamp", "level", "component",
            "message", "message_short", "exception"]
    pl.scan_parquet(PARTS / "*.parquet").select(cols).sink_parquet(OUT)
    pl.scan_parquet(OUT).drop("message").sink_csv(OUT.with_suffix(".csv"))   # CSV: short message only
    shutil.rmtree(PARTS)

    s = pl.scan_parquet(OUT).select(
        pl.col("message").str.len_chars().mean().alias("chars_before"),
        pl.col("message_short").str.len_chars().mean().alias("chars_after"),
        pl.col("message").str.split(" ").list.len().mean().alias("words_before"),
        pl.col("message_short").str.split(" ").list.len().mean().alias("words_after")).collect().row(0, named=True)
    print("\nAverage message length:")
    print(f"  characters: {s['chars_before']:.0f} -> {s['chars_after']:.0f}  ({1 - s['chars_after'] / s['chars_before']:.0%} shorter)")
    print(f"  words:      {s['words_before']:.1f} -> {s['words_after']:.1f}")
    print(f"Files: {OUT} ({OUT.stat().st_size / 1e6:.0f} MB), {OUT.with_suffix('.csv')} "
          f"({OUT.with_suffix('.csv').stat().st_size / 1e9:.2f} GB)")

    ex = (pl.scan_parquet(OUT).select("level", "message", "message_short")
            .filter(pl.col("level").is_in(["WARN", "ERROR"]) | (pl.int_range(pl.len()) % 2_000_000 == 0))
            .unique("message_short", keep="first", maintain_order=True).head(10).collect())
    print("\n10 examples (before -> after):")
    for r in ex.iter_rows(named=True):
        print(f"  [{r['level']}] {r['message'][:110]}\n      -> {r['message_short'][:110]}")
    print(f"\nDone in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
