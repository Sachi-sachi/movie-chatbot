import os, re, math
from typing import List, Dict, Any, Tuple
import pandas as pd
import numpy as np

RE_WORD = re.compile(r"[A-Za-z0-9]+")


def _tokens(text: str) -> List[str]:
    if text is None:
        return []
    return [t.lower() for t in RE_WORD.findall(str(text))]


def _safe_str(x) -> str:
    # Normalize to lowercase, trimmed string, returning "" for NaN/None
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return ""
    s = str(x)
    return s.strip().lower()


class MovieIndex:
    def __init__(self, csv_path: str):
        # Read CSV
        self.df = pd.read_csv(csv_path)

        # Required columns check
        required = [
            "Film",
            "Genre",
            "Lead Studio",
            "Audience score %",
            "Profitability",
            "Rotten Tomatoes %",
            "Worldwide Gross",
            "Year",
        ]
        missing = [c for c in required if c not in self.df.columns]
        if missing:
            raise ValueError(f"CSV is missing columns: {missing}")

        # --- Normalize/clean columns ---
        # String cols: coerce to string safely
        for col in ["Film", "Genre", "Lead Studio", "Worldwide Gross"]:
            if col in self.df.columns:
                self.df[col] = self.df[col].apply(
                    lambda x: "" if pd.isna(x) else str(x).strip()
                )

        # Year → int (coerce errors to NaN, then drop/forward-fill)
        self.df["Year"] = pd.to_numeric(self.df["Year"], errors="coerce")
        # If there are NaNs in Year, try to fill with nearest valid year or drop
        if self.df["Year"].isna().any():
            # Conservative: drop rows missing year (they won't be retrievable anyway)
            self.df = self.df.dropna(subset=["Year"])
        self.df["Year"] = self.df["Year"].astype(int)

        # Numeric metrics (strip symbols/commas first where relevant)
        def _to_number(x):
            if pd.isna(x):
                return np.nan
            s = str(x)
            s = s.replace(",", "").replace("$", "").replace("₹", "")
            s = s.replace("%", "")
            try:
                return float(s)
            except ValueError:
                return np.nan

        for col in ["Audience score %", "Profitability", "Rotten Tomatoes %"]:
            if col in self.df.columns:
                self.df[col] = self.df[col].apply(_to_number)
                # Fill NaNs with 0 to avoid sort errors
                self.df[col] = self.df[col].fillna(0.0)

        # Worldwide Gross: keep as original string for display; also store a numeric for optional sorting
        self.df["__WorldwideGrossNum__"] = (
            self.df["Worldwide Gross"].apply(_to_number).fillna(0.0)
        )

        # Build a searchable text column
        self.df["__text__"] = (
            self.df["Film"].astype(str)
            + " "
            + self.df["Genre"].astype(str)
            + " "
            + self.df["Lead Studio"].astype(str)
            + " "
            + self.df["Year"].astype(str)
        ).str.lower()

        # Precompute tokens per row to speed up retrieval
        self.df["__tokens__"] = self.df["__text__"].apply(_tokens)

        # Unique genres/studios for rough parsing (use safe lowercasing)
        self.genres = sorted(
            {_safe_str(g) for g in self.df["Genre"].tolist() if _safe_str(g)}
        )
        self.studios = sorted(
            {_safe_str(s) for s in self.df["Lead Studio"].tolist() if _safe_str(s)}
        )

    def _parse_year_bounds(self, q: str) -> Tuple[int, int]:
        ql = q.lower()
        years = [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", ql)]
        min_year = int(self.df["Year"].min()) if not self.df.empty else 1900
        max_year = int(self.df["Year"].max()) if not self.df.empty else 2100
        if "before" in ql or "earlier than" in ql:
            if years:
                return (min_year, min(years))
        if any(k in ql for k in ["after", "since", "newer than"]):
            if years:
                return (max(min_year, years[0]), max_year)
        if years:
            y = years[0]
            return (max(min_year, y - 1), min(max_year, y + 1))
        return (min_year, max_year)

    def _parse_metric(self, q: str) -> str:
        ql = q.lower()
        if any(k in ql for k in ["audience", "crowd"]):
            return "Audience score %"
        if any(k in ql for k in ["rotten", "critic", "tomato"]):
            return "Rotten Tomatoes %"
        if any(k in ql for k in ["profit", "roi"]):
            return "Profitability"
        if any(k in ql for k in ["gross", "box office", "worldwide"]):
            return "__WorldwideGrossNum__"
        return "Rotten Tomatoes %"

    def _parse_genre(self, q: str) -> List[str]:
        ql = q.lower()
        return [g for g in self.genres if g and g in ql]

    def _parse_studio(self, q: str) -> List[str]:
        ql = q.lower()
        matched = []
        for s in self.studios:
            s_tokens = [t for t in _tokens(s) if len(t) >= 3]
            if s_tokens and all(t in ql for t in s_tokens):
                matched.append(s)
        return matched

    def _score_overlap(self, query_tokens: List[str], row_tokens: List[str]) -> float:
        if not query_tokens:
            return 0.0
        qs, rs = set(query_tokens), set(row_tokens)
        overlap = len(qs & rs)
        return overlap / (1.0 + math.log(1.0 + len(rs)))

    def search(self, q: str, k: int = 8) -> List[Dict[str, Any]]:
        if self.df.empty:
            return []

        gy = self._parse_genre(q)
        sy = self._parse_studio(q)
        y_min, y_max = self._parse_year_bounds(q)
        metric = self._parse_metric(q)
        topish = any(
            w in q.lower() for w in ["top", "best", "highest", "recommend", "suggest"]
        )

        df = self.df.copy()
        df = df[(df["Year"] >= y_min) & (df["Year"] <= y_max)]

        if gy:
            df = df[df["Genre"].str.lower().isin(gy)]
        if sy:
            df = df[df["Lead Studio"].str.lower().isin(sy)]

        qtokens = _tokens(q)
        df["__score__"] = df["__tokens__"].apply(
            lambda t: self._score_overlap(qtokens, t)
        )

        if metric == "__WorldwideGrossNum__":
            sort_cols = [metric, "__score__"]
        else:
            sort_cols = [metric, "__score__"]

        if topish:
            df = df.sort_values(by=sort_cols, ascending=[False, False])
        else:
            df = df.sort_values(by=["__score__", metric], ascending=[False, False])

        top = df.head(k)
        results = []
        for _, r in top.iterrows():
            results.append(
                {
                    "Film": r["Film"],
                    "Year": int(r["Year"]),
                    "Genre": r["Genre"],
                    "Lead Studio": r["Lead Studio"],
                    "Audience score %": float(r["Audience score %"]),
                    "Rotten Tomatoes %": float(r["Rotten Tomatoes %"]),
                    "Profitability": float(r["Profitability"]),
                    # Keep display as in CSV to preserve symbols/format
                    "Worldwide Gross": r["Worldwide Gross"],
                }
            )
        return results

    def format_context(self, rows: List[Dict[str, Any]]) -> str:
        lines = []
        for r in rows:
            lines.append(
                f"- {r['Film']} ({r['Year']}) — {r['Genre']} | Studio: {r['Lead Studio']} | "
                f"Audience: {r['Audience score %']:.1f}% | RT: {r['Rotten Tomatoes %']:.1f}% | "
                f"Profitability: {r['Profitability']:.2f}x | WW Gross: {r['Worldwide Gross']}"
            )
        return "\n".join(lines)


def load_index() -> MovieIndex:
    data_path = os.getenv("DATA_PATH", "/app/data/movies.csv")
    return MovieIndex(data_path)
