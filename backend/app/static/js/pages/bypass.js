// 旁路匣辅助（本线旁路匣与混釉脏釉段分轨联查）
export function bypassReasonOk(reason) {
  return Boolean(String(reason || "").trim());
}
export async function render_bypass(root, api) {
  const [rows, 影们] = await Promise.all([api("/api/旁路"), api("/api/混釉")]);
  root.innerHTML = "";
  const table = document.createElement("table");
  table.className = "table";
  table.innerHTML =
    "<tr><th>编号</th><th>入窑</th><th>原因</th><th>状态</th></tr>" +
    rows
      .map(
        (r) =>
          `<tr><td>${r.编号}</td><td>${r.入窑编号}</td><td>${r.原因}</td><td>${r.状态}</td></tr>`
      )
      .join("");
  root.appendChild(table);
  const mix = document.createElement("pre");
  mix.className = "card";
  mix.textContent = JSON.stringify(
    (影们 || []).map((x) => ({
      票号: x.票号,
      坯批釉系: x.坯批釉系,
      工艺釉系: x.工艺釉系,
      拒因: x.拒因,
    })),
    null,
    2
  );
  root.appendChild(mix);
}
export function meta_bypass() {
  return { key: "bypass", title: "旁路", product: "窑火台" };
}
