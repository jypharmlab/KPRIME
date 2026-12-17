// 오래된 브라우저에서는 화면 코드가 실행되지 않아 빈 화면만 남는다. 그때 안내 문구를 보여준다.
// 이 파일은 오래된 브라우저에서도 돌아가야 하므로 옛 문법으로만 쓴다.
(function () {
  setTimeout(function () {
    var root = document.getElementById("root");
    if (!root || root.firstChild) return;
    var box = document.createElement("div");
    box.className = "fatal";
    box.appendChild(
      document.createTextNode("화면을 불러오지 못했습니다. 최신 버전의 Chrome, Edge, Safari, Firefox에서 열어 주세요.")
    );
    root.appendChild(box);
  }, 8000);
})();
