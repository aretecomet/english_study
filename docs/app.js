// 영상 목록을 보여주고, 고른 영상의 시간에 맞춰 대본을 노래 가사처럼 내린다.

const message = document.querySelector("#message");
const menu = document.querySelector("#menu");
const videoList = document.querySelector("#video-list");
const pages = {
  list: document.querySelector("#list-page"),
  watch: document.querySelector("#watch-page"),
  words: document.querySelector("#words-page"),
  cards: document.querySelector("#cards-page"),
  add: document.querySelector("#add-page"),
};
const scriptBox = document.querySelector("#script");
const followButton = document.querySelector("#follow");
const koreanToggle = document.querySelector("#korean-toggle");

let player = null;       // 유튜브 플레이어 (리모컨)
let playerReady = false; // 리모컨을 쓸 수 있는지
let videoId = "";        // 지금 열린 영상의 고유번호
let videoTitle = "";     // 지금 열린 영상의 제목
let sentences = [];      // 대본: { start, end, en, ko } 묶음의 목록
let meanings = {};       // 이 영상에 나온 단어들의 뜻
let currentIndex = -1;   // 지금 강조된 문장의 번호. -1은 아직 없다는 뜻
let following = true;    // 대본이 영상을 따라 내려가는 중인지
let resumeLater = false; // 뜻 창을 닫으면 영상을 이어서 재생할지

// 1. 주소의 # 뒤를 보고 화면을 고른다.
//    없음 → 영상 목록, words → 단어장, cards → 외우기, add → 영상 추가, 그 밖에는 영상의 고유번호
function showPage() {
  const name = location.hash.slice(1);
  const page = name === "" ? "list" : ["words", "cards", "add"].includes(name) ? name : "watch";

  for (const key in pages) pages[key].hidden = key !== page;
  menu.hidden = page === "watch";
  document.querySelector("#menu-list").ariaCurrent = page === "list" ? "page" : null;
  document.querySelector("#menu-words").ariaCurrent = page === "words" || page === "cards" ? "page" : null;
  document.querySelector("#menu-add").ariaCurrent = page === "add" ? "page" : null;
  document.title = "나의 영어 공부";
  showMessage("");
  closeWord();
  resumeLater = false;
  if (playerReady) player.pauseVideo();

  if (page === "list") showList();
  if (page === "words") showWords();        // words.js
  if (page === "cards") startCardsPage();   // cards.js
  if (page === "watch") openVideo(name);
}

function showMessage(text) {
  message.textContent = text;
  message.hidden = text === "";
}

// PC에서 만들어 둔 파일을 받는다. no-cache: 그사이 바뀌었는지 서버에 매번 확인한다.
async function getFile(path) {
  const response = await fetch(path, { cache: "no-cache" });
  if (!response.ok) throw new Error(`파일을 받지 못함: ${path}`);
  return response.json();
}

// 2. 영상 목록을 그린다. 누르면 주소가 #고유번호로 바뀐다.
async function showList() {
  try {
    const videos = await getFile("videos.json");
    videoList.replaceChildren(...videos.map((video) => {
      const picture = document.createElement("img");
      picture.src = `https://i.ytimg.com/vi/${video.id}/mqdefault.jpg`;
      picture.alt = "";
      const link = makeElement("a", "video-item", "");
      link.href = `#${video.id}`;
      link.append(picture, makeElement("span", "", video.title));
      return link;
    }));
  } catch {
    if (location.hash.slice(1) === "") showMessage("영상 목록을 불러오지 못했습니다.");
  }
}

// 3. 고른 영상의 대본을 받아서 그리고, 플레이어에 영상을 넣는다.
async function openVideo(id) {
  if (id === videoId && sentences.length > 0) {  // 보던 영상으로 돌아왔으면 보던 자리 그대로 둔다
    document.title = videoTitle;
    if (following) scrollToCurrent();
    return;
  }
  videoId = id;
  sentences = [];
  currentIndex = -1;
  setFollowing(true);
  scriptBox.replaceChildren();
  preparePlayer();

  try {
    const data = await getFile(`videos/${id}.json`);
    if (location.hash.slice(1) !== id) return;  // 기다리는 사이에 다른 화면으로 갔다
    sentences = data.sentences;
    meanings = data.words;
    videoTitle = data.title;
    document.title = videoTitle;
    scriptBox.replaceChildren(...sentences.map(makeLine));
    scriptBox.scrollTop = 0;
  } catch {
    if (location.hash.slice(1) === id) showMessage("대본을 불러오지 못했습니다.");
  }
}

// 문장 하나를 [시간 버튼 + 영어 + 한국어] 묶음으로 만든다.
function makeLine(sentence) {
  const time = makeElement("button", "time", formatTime(sentence.start));
  time.type = "button";
  time.setAttribute("aria-label", `${time.textContent}부터 재생`);
  time.addEventListener("click", () => playFrom(sentence.start));

  const english = makeElement("p", "en", "");
  english.lang = "en";
  english.append(...splitWords(sentence.en));  // words.js: 단어마다 누를 수 있게 나눈다

  const line = makeElement("section", "line", "");
  line.append(time, english, makeElement("p", "ko", sentence.ko));
  return line;
}

function formatTime(seconds) {
  const minutes = Math.floor(seconds / 60);
  const rest = Math.floor(seconds % 60);
  return `${minutes}:${String(rest).padStart(2, "0")}`;
}

// 4. 플레이어는 처음 한 번만 만들고, 다음부터는 영상만 바꿔 끼운다.
function preparePlayer() {
  if (!window.YT?.Player || videoId === "") return;  // 아직 준비 전이면 아래에서 다시 불린다
  if (playerReady) {
    player.cueVideoById(videoId);
  } else if (!player) {
    player = new YT.Player("player", {
      videoId,
      playerVars: { playsinline: 1 },  // 아이폰에서 저절로 전체 화면이 되지 않게 한다
      events: {
        onReady: () => {
          playerReady = true;
          // 준비하는 사이에 다른 영상을 골랐을 수 있으니 지금 고른 영상을 넣는다
          player.cueVideoById(videoId);
        },
      },
    });
  }
}

// 유튜브 프로그램이 다 받아지면, 유튜브가 이 이름의 함수를 불러준다.
window.onYouTubeIframeAPIReady = preparePlayer;

function playFrom(seconds) {
  if (!playerReady) return;
  closeWord();
  resumeLater = false;
  setFollowing(true);
  player.seekTo(seconds, true);
  player.playVideo();
}

// 5. 1초에 네 번 영상 시간을 확인하고, 문장이 바뀌었으면 강조를 옮긴다.
function update() {
  if (!playerReady || pages.watch.hidden || sentences.length === 0) return;
  const now = player.getCurrentTime() + 0.05;  // 이동 직후의 작은 시간 오차를 메운다

  // 이미 시작한 문장 중 마지막 것이 지금 나오는 문장이다.
  const index = sentences.findLastIndex((sentence) => sentence.start <= now);
  if (index === currentIndex) return;

  scriptBox.children[currentIndex]?.classList.remove("current");
  scriptBox.children[index]?.classList.add("current");
  currentIndex = index;
  if (following) scrollToCurrent();
}

// 지금 문장이 대본 칸의 위에서 1/4쯤에 오도록 내린다. 다음 문장이 미리 보이게 하기 위해서다.
function scrollToCurrent() {
  const line = scriptBox.children[currentIndex];
  if (line) scriptBox.scrollTo({ top: line.offsetTop - scriptBox.clientHeight / 4 });
}

// 6. 손으로 대본을 움직이면 따라가기를 멈추고, 버튼을 누르면 다시 따라간다.
function setFollowing(value) {
  following = value;
  followButton.hidden = value;
}

function stopFollowing() {
  if (currentIndex >= 0) setFollowing(false);
}

scriptBox.addEventListener("touchmove", stopFollowing, { passive: true });  // 폰: 손가락
scriptBox.addEventListener("wheel", stopFollowing, { passive: true });      // PC: 마우스 휠

followButton.addEventListener("click", () => {
  setFollowing(true);
  scrollToCurrent();
});

// 7. 단어를 누르면 영상을 멈추고 뜻을 보여준다. 단어마다 따로 듣지 않고 대본 칸 하나에서 듣는다.
scriptBox.addEventListener("click", (event) => {
  const element = event.target.closest(".word");
  if (!element) return;
  if (playerReady && player.getPlayerState() === YT.PlayerState.PLAYING) {
    player.pauseVideo();
    resumeLater = true;
  }
  const lineNumber = [...scriptBox.children].indexOf(element.closest(".line"));
  const entries = meanings[normalize(element.textContent)] ?? [];
  openWord(element, entries, sentences[lineNumber], videoId);  // words.js
});

document.querySelector("#word-close").addEventListener("click", () => {
  closeWord();
  if (resumeLater) player.playVideo();
  resumeLater = false;
});

// 8. 한국어를 숨기거나 보여준다. 문장마다 지우지 않고, 대본 칸에 표시만 붙이면 CSS가 모두 숨긴다.
function setKorean(hidden) {
  // 한국어가 사라지면 대본 길이가 바뀐다. 보던 문장이 제자리에 있도록 위치를 기억해 둔다.
  const top = scriptBox.scrollTop;
  const line = [...scriptBox.children].find((box) => box.offsetTop + box.offsetHeight > top);
  const distance = line ? line.offsetTop - top : 0;

  scriptBox.classList.toggle("hide-korean", hidden);
  koreanToggle.textContent = hidden ? "한국어 보이기" : "한국어 숨기기";

  if (line) scriptBox.scrollTo({ top: line.offsetTop - distance, behavior: "instant" });
  if (following) scrollToCurrent();
}

koreanToggle.addEventListener("click", () => {
  const hidden = !scriptBox.classList.contains("hide-korean");
  localStorage.setItem("hideKorean", hidden);  // 다음에 열 때도 그대로 두려고 적어 둔다
  setKorean(hidden);
});

setKorean(localStorage.getItem("hideKorean") === "true");  // 저장소에는 글자로 남아서 "true"와 비교한다

window.addEventListener("hashchange", showPage);  // 화면을 옮기거나 '뒤로'를 눌렀을 때
showPage();                                       // 처음 열었을 때
setInterval(update, 250);
