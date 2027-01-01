"""공개 사전 두 개를 합쳐 dictionary.json을 만든다. 처음 한 번만 실행하면 된다.

1순위: 한국어 위키낱말사전 (kaikki.org 추출본). 영어 단어를 한국어로 풀이한다.
2순위: kengdic. 한영사전이라서 거꾸로 뒤집어 쓴다. 1순위에 없는 단어만 채운다.
"""

import csv
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
WIKTIONARY = HERE / "dictionary_source" / "ko-extract.jsonl.gz"
KENGDIC = HERE / "dictionary_source" / "kengdic.tsv"
MAX_MEANINGS = 5
POS = {
    "noun": "명사", "verb": "동사", "adj": "형용사", "adv": "부사", "prep": "전치사",
    "pron": "대명사", "conj": "접속사", "intj": "감탄사", "name": "고유명사",
    "num": "수사", "article": "관사", "det": "한정사",
}


def has_korean(text):
    return re.search("[가-힣]", text) is not None


def clean_meaning(text):
    """한국어가 없는 괄호 설명을 지우고 공백을 정리한다."""
    text = re.sub(r"\([^가-힣()]*\)", "", text)
    return " ".join(text.split()).strip(" ,")


def read_wiktionary():
    lower, capital = defaultdict(list), defaultdict(list)
    with gzip.open(WIKTIONARY, "rt", encoding="utf-8") as file:
        for row in file:
            item = json.loads(row)
            if item.get("lang_code") != "en":
                continue
            meanings = []
            for sense in item.get("senses", []):
                text = clean_meaning(" ".join(sense.get("glosses", [])))
                if "알파벳" in text and len(item["word"]) == 1:
                    continue  # I(나), a(하나의)를 글자 이름으로 풀이한 것은 뺀다
                # 괄호 안에만 한국어가 있으면 뜻이 아니라 설명이므로 버린다.
                if has_korean(re.sub(r"\(.*?\)", "", text)) and text not in meanings:
                    meanings.append(text)
            if meanings:
                word = item["word"]
                target = lower if word == word.lower() else capital
                target[word.lower()].append(
                    {"pos": POS.get(item.get("pos"), ""), "meanings": meanings[:MAX_MEANINGS]}
                )
    # us(우리를)와 US(미국)처럼 겹치면 소문자 단어를 쓴다.
    return {**capital, **lower}


def read_kengdic():
    """'예외 = exception'을 'exception = 예외'로 뒤집는다."""
    found = defaultdict(list)
    with open(KENGDIC, encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE):
            korean = " ".join((row["surface"] or "").split())
            if not has_korean(korean):
                continue
            parts = re.split(r"[;,/]", re.sub(r"\(.*?\)", "", row["gloss"] or ""))
            for part in parts:
                word = re.sub(r"^(to|a|an|the) ", "", part.strip().lower())
                if re.fullmatch("[a-z]+", word):
                    # 영어 뜻이 적고 한국어가 짧을수록 정확한 짝일 가능성이 높다.
                    found[word].append((len(parts), len(korean), korean))
    return {
        word: [{"pos": "", "meanings": list(dict.fromkeys(k for *_, k in sorted(options)))[:MAX_MEANINGS]}]
        for word, options in found.items()
    }


if __name__ == "__main__":
    entries = {**read_kengdic(), **read_wiktionary()}  # 겹치면 뒤에 온 위키낱말사전이 이긴다
    (HERE / "dictionary.json").write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    print(f"사전 완성: {len(entries)}단어")
