// 단어의 동작: 뜻 창, 저장, 단어장 화면, 백업.

const wordPanel = document.querySelector("#word-panel");
const wordTitle = document.querySelector("#word-title");
const wordMeanings = document.querySelector("#word-meanings");
const wordLink = document.querySelector("#word-link");
const saveButton = document.querySelector("#word-save");
const wordList = document.querySelector("#word-list");
const startCards = document.querySelector("#start-cards");
const importFile = document.querySelector("#import-file");
const backupResult = document.querySelector("#backup-result");

let openedWord = null;     // 뜻 창에 떠 있는 단어를 저장할 모양으로 만들어 둔 것
let openedElement = null;  // 대본에서 누른 글자

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

// 1. 저장소. localStorage에는 글자만 넣을 수 있어서, 목록을 JSON 글자로 바꿔 넣고 꺼낼 때 되돌린다.
function loadWords() {
  return JSON.parse(localStorage.getItem("words") ?? "[]");
}

function storeWords(words) {
  localStorage.setItem("words", JSON.stringify(words));
}

// 2. 영어 문장을 단어와 나머지(공백, 문장부호)로 나눈다. dictionary.py와 같은 규칙이다.
function splitWords(text) {
  // 나눈 결과의 홀수 번째가 항상 단어다
  return text.split(/([A-Za-z]+(?:['’][A-Za-z]+)*)/).map((piece, i) => {
    return i % 2 === 1 ? makeElement("span", "word", piece) : piece;
  });
}

function normalize(word) {
  return word.toLowerCase().replaceAll("’", "'");
}

// 3. 뜻 창을 연다. entries는 PC에서 미리 찾아 대본 파일에 넣어 둔 뜻이다.
function openWord(element, entries, sentence, videoId) {
  const form = normalize(element.textContent);
  const word = entries[0]?.word ?? form;
  openedWord = {
    word,
    meaning: shortMeaning(entries),
    form,  // 문장 속 모양. 카드에서 그 단어를 강조할 때 쓴다
    en: sentence.en,
    ko: sentence.ko,
    videoId,
    level: 0,  // 연속으로 맞힌 횟수
    due: 0,    // 다음에 외울 시각. 0이면 바로
  };

  openedElement?.classList.remove("selected");
  openedElement = element;
  element.classList.add("selected");

  wordTitle.textContent = word;
  wordLink.href = `https://en.dict.naver.com/#/search?query=${encodeURIComponent(word)}`;
  wordMeanings.replaceChildren(...drawEntries(entries));
  showSaved(loadWords().some((item) => item.word === word));
  wordPanel.hidden = false;
  wordMeanings.scrollTop = 0;
}

function drawEntries(entries) {
  if (entries.length === 0) return [makeElement("p", "", "사전에 없는 단어입니다. 아래 링크에서 확인해 주세요.")];
  return entries.map((entry) => {
    const list = makeElement("ol", "", "");
    list.append(...entry.meanings.map((meaning) => makeElement("li", "", meaning)));
    const box = makeElement("div", "entry", "");
    box.append(makeElement("p", "entry-label", [entry.word, entry.pos].filter(Boolean).join(" · ")), list);
    return box;
  });
}

// 단어장에는 앞의 뜻 몇 개만 짧게 남긴다.
function shortMeaning(entries) {
  return entries.slice(0, 3).map((entry) => entry.meanings.slice(0, 2).join(", ")).join(" / ");
}

function closeWord() {
  wordPanel.hidden = true;
  openedElement?.classList.remove("selected");
  openedElement = null;
  openedWord = null;
}

function showSaved(saved) {
  saveButton.disabled = saved;
  saveButton.textContent = saved ? "저장됨" : "저장";
}

saveButton.addEventListener("click", () => {
  storeWords([openedWord, ...loadWords()]);
  showSaved(true);
  navigator.storage?.persist?.();  // 공간이 부족해도 지우지 말아 달라고 브라우저에 부탁한다
});

// 4. 단어장 화면을 그린다.
function showWords() {
  const words = loadWords();
  const count = words.filter(isDue).length;  // cards.js에 있는 함수
  startCards.hidden = count === 0;
  startCards.textContent = `외우기 시작 (${count}개)`;

  if (words.length === 0) {
    wordList.replaceChildren(makeElement("p", "empty", "저장한 단어가 없습니다. 대본에서 단어를 눌러 저장해 보세요."));
    return;
  }
  wordList.replaceChildren(...words.map((item) => {
    const remove = makeElement("button", "remove", "삭제");
    remove.type = "button";
    remove.setAttribute("aria-label", `${item.word} 삭제`);
    remove.addEventListener("click", () => {
      if (!confirm(`'${item.word}'을(를) 단어장에서 지울까요?`)) return;
      storeWords(loadWords().filter((other) => other.word !== item.word));
      showWords();
    });

    const box = makeElement("article", "saved-word", "");
    box.append(
      remove,
      makeElement("h2", "", item.word),
      makeElement("p", "meaning", item.meaning || "사전에 뜻이 없는 단어"),
      makeElement("p", "example", item.en),
      makeElement("p", "next-date", nextDateText(item)),
    );
    return box;
  }));
}

// 5. 백업. 단어장을 파일로 내려받고, 그 파일을 다시 읽어 합친다.
document.querySelector("#export").addEventListener("click", () => {
  const file = new Blob([JSON.stringify(loadWords(), null, 1)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = `단어장-${new Date().toLocaleDateString("sv")}.json`;  // sv: 2027-01-01 모양의 날짜
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
});

document.querySelector("#import").addEventListener("click", () => importFile.click());

importFile.addEventListener("change", async () => {
  try {
    const items = JSON.parse(await importFile.files[0].text());
    const words = loadWords();
    const known = new Set(words.map((item) => item.word));
    const added = [];
    for (const item of items) {
      if (typeof item.word !== "string" || item.word === "") throw new Error("단어장 파일이 아님");
      if (known.has(item.word)) continue;  // 이미 있는 단어는 이 기기의 기록을 지킨다
      known.add(item.word);
      added.push({
        word: item.word,
        meaning: String(item.meaning ?? ""),
        form: String(item.form ?? item.word),
        en: String(item.en ?? ""),
        ko: String(item.ko ?? ""),
        videoId: String(item.videoId ?? ""),
        level: Number(item.level) || 0,
        due: Number(item.due) || 0,
      });
    }
    storeWords([...words, ...added]);
    showWords();
    backupResult.textContent = `${added.length}개를 가져왔습니다.`;
  } catch {
    backupResult.textContent = "단어장 파일을 읽지 못했습니다. 내보낸 파일이 맞는지 확인해 주세요.";
  }
  importFile.value = "";  // 같은 파일을 다시 골라도 동작하게 한다
});
