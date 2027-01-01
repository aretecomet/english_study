// 외우기 카드: 맞힌 단어는 점점 뜸하게, 틀린 단어는 바로 다시 보여준다.

const cardsPage = document.querySelector("#cards-page");

// 연속으로 1번, 2번, 3번... 맞혔을 때 며칠 뒤에 다시 볼지
const DAYS = [1, 3, 7, 14, 30];

let queue = [];  // 이번에 외울 단어들의 줄. 맨 앞이 지금 카드

function isDue(item) {
  return item.due <= Date.now();
}

// 오늘 0시를 기준으로 n일 뒤. 밤에 외워도 다음 날 아침이면 다시 나온다.
function daysLater(n) {
  const date = new Date();
  date.setHours(0, 0, 0, 0);
  date.setDate(date.getDate() + n);
  return date.getTime();
}

function nextDateText(item) {
  if (isDue(item)) return "지금 외울 차례";
  return `다음 복습: ${new Date(item.due).toLocaleDateString("ko", { month: "long", day: "numeric" })}`;
}

// 1. 외울 때가 된 단어만 줄을 세운다. 덜 외운 단어가 앞에 온다.
function startCardsPage() {
  queue = loadWords().filter(isDue).sort((a, b) => a.level - b.level);
  drawCard();
}

// 2. 카드 앞면: 단어와 원래 문장만 보여준다.
function drawCard() {
  if (queue.length === 0) {
    const back = makeElement("a", "main-button", "단어장으로");
    back.href = "#words";
    cardsPage.replaceChildren(makeElement("p", "empty", "지금 외울 단어를 모두 마쳤습니다."), back);
    return;
  }

  const item = queue[0];
  const sentence = makeElement("p", "en", "");
  sentence.lang = "en";
  sentence.append(...splitWords(item.en));
  for (const word of sentence.children) {
    if (normalize(word.textContent) === item.form) word.classList.add("selected");
  }

  const title = makeElement("h1", "", item.word);
  title.lang = "en";
  const show = makeButton("뜻 보기", "main-button", () => showAnswer(item, card, show));
  const card = makeElement("article", "card", "");
  card.append(title, sentence, show);
  cardsPage.replaceChildren(makeElement("p", "left-count", `남은 카드 ${queue.length}장`), card);
}

function makeButton(text, className, action) {
  const button = makeElement("button", className, text);
  button.type = "button";
  button.addEventListener("click", action);
  return button;
}

// 3. 카드 뒷면: 뜻과 번역을 보여주고, 알았는지 묻는다.
function showAnswer(item, card, show) {
  const answers = makeElement("div", "answers", "");
  answers.append(
    makeButton("몰랐어요", "", () => answer(item, false)),
    makeButton("알았어요", "main-button", () => answer(item, true)),
  );
  show.replaceWith(
    makeElement("p", "meaning", item.meaning || "사전에 뜻이 없는 단어"),
    makeElement("p", "ko", item.ko),
    answers,
  );
}

// 4. 대답에 따라 다음에 볼 날을 정하고 바로 저장한다.
function answer(item, knew) {
  queue.shift();
  if (knew) {
    item.due = daysLater(DAYS[Math.min(item.level, DAYS.length - 1)]);
    item.level += 1;
  } else {
    item.due = 0;
    item.level = 0;
    queue.push(item);  // 줄 맨 뒤로 보내 이번에 한 번 더 본다
  }
  storeWords(loadWords().map((other) => (other.word === item.word ? item : other)));
  drawCard();
}
