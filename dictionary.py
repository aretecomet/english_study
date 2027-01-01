"""대본에 나온 단어의 기본형을 찾고, dictionary.json에서 뜻을 꺼낸다."""

import json
import re
from pathlib import Path

import simplemma

ENTRIES = json.loads(Path(__file__).with_name("dictionary.json").read_text(encoding="utf-8"))
WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*")  # words.js도 같은 규칙으로 단어를 나눈다
SHORT_FORMS = {"won't": "will", "can't": "can", "shan't": "shall", "ain't": "be"}
# simplemma가 기본형을 찾지 못하거나, 기본형이 둘인 단어
MORE_FORMS = {
    "left": "leave", "thought": "think", "felt": "feel", "broke": "break", "shot": "shoot",
    "bit": "bite", "rose": "rise", "building": "build", "feeling": "feel", "lives": "life",
}


def normalize(word):
    return word.lower().replace("’", "'")


def lookup(word):
    """단어 모양 그대로와 기본형, 둘 다 찾아서 돌려준다."""
    word = SHORT_FORMS.get(word, word)
    word = re.sub(r"(n't|'(s|re|ll|d|ve|m))$", "", word)  # don't → do, it's → it
    base = simplemma.lemmatize(word, lang="en").lower()

    # meaning, interesting 같은 -ing 단어는 그 자체의 뜻으로 쓰일 때가 많아 먼저 보여준다.
    forms = [word, base] if word.endswith("ing") else [base, word]
    if word in MORE_FORMS:
        forms.append(MORE_FORMS[word])

    return [
        {"word": form, **entry}
        for form in dict.fromkeys(forms)  # 같은 단어가 두 번 들어가지 않게 한다
        for entry in ENTRIES.get(form, [])
    ]


def find_meanings(sentences):
    """대본에 나온 모든 단어의 뜻을 찾는다. 폰에는 사전이 없기 때문이다."""
    words = {normalize(word) for sentence in sentences for word in WORD.findall(sentence["en"])}
    return {word: lookup(word) for word in sorted(words)}
