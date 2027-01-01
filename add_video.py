"""유튜브 링크를 받아, 화면이 읽을 대본 파일을 docs 폴더에 만든다."""

import json
import re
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

SITE = Path(__file__).parent / "docs"
ENGLISH = ["en", "en-US", "en-GB"]
KOREAN = ["ko", "ko-KR"]
MAX_SECONDS = 15  # 문장이 끝나지 않아도 이보다 길어지면 끊는다
CREDIT = re.compile(r"(Translator|Reviewer|Transcriber|번역|검토)\s*:")
SENTENCE_END = re.compile(r"[.?!…][\"'”’)]*$|\)$")  # . ? ! 또는 (박수) 같은 괄호로 끝남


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


def group_sentences(lines):
    """영어 자막 줄을 문장이 끝날 때까지 이어 붙인다."""
    sentences = []
    current = None
    for line in lines:
        if current is None:
            current = {"start": line["start"], "end": line["end"], "en": line["text"], "ko": ""}
        else:
            current["end"] = line["end"]
            current["en"] += " " + line["text"]

        too_long = current["end"] - current["start"] >= MAX_SECONDS
        if SENTENCE_END.search(line["text"]) or too_long:
            sentences.append(current)
            current = None
    if current:
        sentences.append(current)
    return sentences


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
    transcripts = YouTubeTranscriptApi().list(video_id)
    sentences = group_sentences(fetch_lines(transcripts, ENGLISH, "영어"))
    add_korean(sentences, fetch_lines(transcripts, KOREAN, "한국어"))
    title = fetch_title(video_id)

    write_json(SITE / "videos" / f"{video_id}.json", {
        "title": title,
        "sentences": sentences,
        "words": find_meanings(sentences),
    })

    # 목록의 맨 앞에 넣는다. 이미 있던 영상이면 중복되지 않게 옛것을 뺀다.
    list_file = SITE / "videos.json"
    videos = json.loads(list_file.read_text(encoding="utf-8")) if list_file.exists() else []
    others = [video for video in videos if video["id"] != video_id]
    write_json(list_file, [{"id": video_id, "title": title}, *others])
    return title, len(sentences)


if __name__ == "__main__":
    link = sys.argv[1] if len(sys.argv) > 1 else input("유튜브 링크를 붙여넣고 엔터: ")
    try:
        title, count = add_video(link)
        print(f"완성: {title} ({count}문장)")
    except ValueError as error:  # 링크가 틀렸거나, 필요한 자막이 없음
        sys.exit(str(error))
    except (CouldNotRetrieveTranscript, requests.RequestException) as error:
        sys.exit(f"유튜브에서 정보를 가져오지 못했습니다. ({type(error).__name__})")
