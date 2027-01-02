"""유튜브 링크를 받아 대본 파일을 만들고, 깃허브에 올려 폰에서 볼 수 있게 한다."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from youtube_transcript_api import (
    CouldNotRetrieveTranscript,
    NoTranscriptFound,
    YouTubeTranscriptApi,
)

from dictionary import find_meanings

PROJECT = Path(__file__).parent
SITE = PROJECT / "docs"
# 설치 직후라 PC가 git의 위치를 아직 모르면 기본 설치 위치를 쓴다
GIT = shutil.which("git") or r"C:\Program Files\Git\cmd\git.exe"
ENGLISH = ["en", "en-US", "en-GB"]
KOREAN = ["ko", "ko-KR"]
MAX_SECONDS = 12  # 이보다 긴 문장은 쉼표에서 나눈다
MIN_WORDS = 3  # "Yeah." 같은 짧은 말은 따로 떼지 않고 다음 문장과 함께 둔다
CREDIT = re.compile(r"(Translator|Reviewer|Transcriber|번역|검토)\s*:")
SPEAKER = re.compile(r"[A-Z]{2}:$")  # CA: 처럼 말하는 사람 표시
SENTENCE_END = re.compile(r"(?<!\bMr)(?<!\bMs)(?<!\bDr)(?<!\bMrs)[.?!…][\"'”’)]*$")
NEXT_START = re.compile(r"[\"'“‘]?[A-Z0-9]")  # 다음 문장은 대문자나 숫자로 시작한다
JOINING = {"and", "but", "so", "because", "which", "or", "where", "if", "then", "that's"}


def get_video_id(link):
    """링크에서 영상 고유번호 11글자를 꺼낸다."""
    parts = urlparse(link.strip())
    host = (parts.hostname or "").removeprefix("www.").removeprefix("m.")
    video_id = ""
    if host == "youtu.be":  # 공유 버튼이 주는 짧은 링크
        video_id = parts.path.strip("/")
    elif host == "youtube.com":
        video_id = parse_qs(parts.query).get("v", [""])[0]

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("올바른 유튜브 영상 링크가 아닙니다.")
    return video_id


def fetch_lines(transcripts, languages, name):
    """사람이 만든 자막만 받는다. 자동 자막은 틀린 곳이 많고 마침표가 없을 때도 있다."""
    try:
        found = transcripts.find_manually_created_transcript(languages)
    except NoTranscriptFound:
        raise ValueError(f"이 영상에는 사람이 만든 {name} 자막이 없습니다.") from None

    lines = [
        {
            "start": line.start,
            "end": line.start + line.duration,
            "text": " ".join(line.text.split()),  # 줄바꿈과 겹친 공백 정리
        }
        for line in found.fetch()
    ]
    return [line for line in lines if line["text"] and not CREDIT.match(line["text"])]


def split_into_words(lines):
    """줄을 단어로 쪼개고, 글자 수에 비례해서 단어마다 시간을 나눠 준다."""
    words = []
    for line in lines:
        # "rockets.EM:"이나 "How?(Laughter)"처럼 붙어 있는 곳을 띄운다
        text = re.sub(r"(?<=[^\sA-Z(])(?=[A-Z]{2}: )|(?<=[^\s(])(?=\([A-Z])", " ", line["text"]).split()
        time = line["start"]
        per_letter = (line["end"] - line["start"]) / sum(len(word) for word in text)
        for word in text:
            end = time + per_letter * len(word)
            words.append({"start": time, "end": end, "text": word})
            time = end
    return words


def is_sentence_end(sentence, following):
    """지금까지 모은 단어들(sentence)이 following 앞에서 끝나는지 판단한다."""
    last = sentence[-1]["text"]
    if SPEAKER.match(following) or re.match(r"\([A-Z]", following):  # 다른 사람의 말, (Laughter)
        return True
    if re.match(r"\([A-Z]", sentence[0]["text"]):  # (Rocket launch)처럼 괄호로 된 표시
        return last.endswith(")")
    spoken = [word for word in sentence if not SPEAKER.match(word["text"])]
    return bool(len(spoken) >= MIN_WORDS
                and SENTENCE_END.search(last) and NEXT_START.match(following))


def split_long(sentence):
    """너무 긴 문장은 가운데에서 가까운 쉼표나 -- 뒤에서 둘로 나눈다."""
    start, end = sentence[0]["start"], sentence[-1]["end"]
    if end - start <= MAX_SECONDS:
        return [sentence]

    def distance(i):  # 가운데에서 먼 정도. and, but 앞은 나누기 좋은 자리라 조금 깎아 준다
        bonus = 4 if sentence[i]["text"].lower() in JOINING else 0
        return abs(sentence[i]["start"] - (start + end) / 2) - bonus

    places = [i for i in range(6, len(sentence) - 5)
              if re.search(r"(,|--|—|;|:)[\"”]?$", sentence[i - 1]["text"])]
    if not places:
        return [sentence]
    cut = min(places, key=distance)
    return split_long(sentence[:cut]) + split_long(sentence[cut:])


def group_sentences(lines):
    """영어 자막을 문장 단위로 다시 묶는다."""
    words = split_into_words(lines)
    groups = []
    current = []
    for i, word in enumerate(words):
        current.append(word)
        if i + 1 == len(words) or is_sentence_end(current, words[i + 1]["text"]):
            groups.extend(split_long(current))
            current = []
    return [
        {
            "start": round(group[0]["start"], 2),
            "end": round(group[-1]["end"], 2),
            "en": " ".join(word["text"] for word in group),
            "ko": "",
        }
        for group in groups
    ]


def add_korean(sentences, korean_lines):
    """한국어 줄마다, 나오는 시간이 가장 많이 겹치는 영어 문장을 찾아 붙인다."""
    for line in korean_lines:
        best = max(
            sentences,
            key=lambda s: min(s["end"], line["end"]) - max(s["start"], line["start"]),
        )
        best["ko"] = f'{best["ko"]} {line["text"]}'.strip()


def fetch_title(video_id):
    response = requests.get(
        "https://www.youtube.com/oembed",
        params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()["title"]


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def add_video(link):
    video_id = get_video_id(link)
    script_file = SITE / "videos" / f"{video_id}.json"
    if script_file.exists():  # 직접 번역한 대본은 유튜브 자막으로 덮어쓰지 않는다
        script = json.loads(script_file.read_text(encoding="utf-8"))
        if "translator" in script:
            return {"id": video_id, "title": script["title"], "count": len(script["sentences"])}

    transcripts = YouTubeTranscriptApi().list(video_id)
    sentences = group_sentences(fetch_lines(transcripts, ENGLISH, "영어"))
    add_korean(sentences, fetch_lines(transcripts, KOREAN, "한국어"))
    title = fetch_title(video_id)

    write_json(script_file, {
        "title": title,
        "sentences": sentences,
        "words": find_meanings(sentences),
    })

    # 목록의 맨 앞에 넣는다. 이미 있던 영상이면 중복되지 않게 옛것을 뺀다.
    list_file = SITE / "videos.json"
    videos = json.loads(list_file.read_text(encoding="utf-8")) if list_file.exists() else []
    others = [video for video in videos if video["id"] != video_id]
    write_json(list_file, [{"id": video_id, "title": title}, *others])
    return {"id": video_id, "title": title, "count": len(sentences)}


def git(*command):
    """git 명령을 실행한다. 실패하면 CalledProcessError가 나서 다음으로 넘어가지 않는다."""
    return subprocess.run([GIT, *command], cwd=PROJECT, check=True, capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stdout


def upload(title):
    """영상 데이터만 커밋하고 푸시한다. 고치던 중인 다른 파일은 건드리지 않는다."""
    data = ["docs/videos", "docs/videos.json"]
    git("add", *data)
    if git("status", "--porcelain", "--", *data):  # 바뀐 것이 있을 때만 커밋한다
        git("commit", "-m", f"영상 추가: {title}", "--", *data)
    git("push")  # 지난번에 올리지 못한 커밋이 있으면 함께 올라간다


def add_and_upload(link):
    """대본을 만들고 올린다. 사용자가 알아야 할 문제는 ValueError에 설명을 담아 알린다."""
    try:
        result = add_video(link)
    except (CouldNotRetrieveTranscript, requests.RequestException) as error:
        raise ValueError(f"유튜브에서 정보를 가져오지 못했습니다. ({type(error).__name__})") from error

    try:
        upload(result["title"])
        result["uploaded"] = True
    except (FileNotFoundError, subprocess.CalledProcessError) as error:
        print(getattr(error, "stderr", None) or error)  # 자세한 이유는 검은 창에 남긴다
        result["uploaded"] = False
    return result


if __name__ == "__main__":
    link = sys.argv[1] if len(sys.argv) > 1 else input("유튜브 링크를 붙여넣고 엔터: ")
    print("대본을 만들어 올리는 중...")
    try:
        result = add_and_upload(link)
    except ValueError as error:
        sys.exit(str(error))
    print(f'대본 완성: {result["title"]} ({result["count"]}문장)')
    if not result["uploaded"]:
        sys.exit("깃허브에는 올리지 못했습니다. 인터넷을 확인하고 같은 링크로 다시 실행해 주세요.")
    print("깃허브에 올렸습니다. 1~2분 뒤 폰에서 새로고침하세요.")
