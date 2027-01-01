// 영상 추가: 링크를 내 PC의 서버(server.py)에 보내고 결과를 보여준다.

const addForm = document.querySelector("#add-form");
const addLink = document.querySelector("#add-link");
const addButton = document.querySelector("#add-button");
const addResult = document.querySelector("#add-result");
const addOpen = document.querySelector("#add-open");

// 주소가 localhost면 내 PC에서 연 것이다. 폰에서는 처리할 서버가 없으므로 메뉴를 숨겨 둔다.
document.querySelector("#menu-add").hidden = location.hostname !== "localhost";

addForm.addEventListener("submit", async (event) => {
  event.preventDefault();  // 폼의 원래 동작(페이지 새로고침)을 막는다
  addButton.disabled = true;
  addOpen.hidden = true;
  addResult.textContent = "자막을 받아 대본을 만드는 중입니다. 10초쯤 걸립니다.";
  addResult.textContent = await sendLink(addLink.value);
  addButton.disabled = false;
});

// 링크를 보내고, 화면에 보여줄 말을 돌려준다.
async function sendLink(link) {
  let response, result;
  try {
    response = await fetch("/add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ link }),
    });
    result = await response.json();
  } catch {
    return "PC의 서버에 연결하지 못했습니다. start.bat을 실행한 뒤 다시 해주세요.";
  }
  if (!response.ok) return result.error;

  if (result.id === videoId) videoId = "";  // 보던 영상을 다시 만들었으면 새 대본을 받게 한다
  addLink.value = "";
  addOpen.href = `#${result.id}`;
  addOpen.hidden = false;
  return `완성: ${result.title} (${result.count}문장)\n` + (result.uploaded
    ? "깃허브에도 올렸습니다. 1~2분 뒤 폰에서 새로고침하세요."
    : "이 PC에서는 볼 수 있지만 깃허브에는 올리지 못했습니다. 인터넷을 확인하고 같은 링크로 다시 해주세요.");
}
