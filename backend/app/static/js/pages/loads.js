// 入窑装载辅助
export function loadPayload(form) {
  return {
    编号: form.编号,
    坯批编号: form.坯批编号,
    工艺编号: form.工艺编号,
    窑位: form.窑位,
    实测峰值: Number(form.实测峰值 || 0),
  };
}
export async function render_loads(root, api) {
  root.innerHTML = "";
  const [rows, 影们] = await Promise.all([api("/api/入窑"), api("/api/混釉")]);
  const table = document.createElement("table");
  table.className = "table";
  table.innerHTML =
    "<tr><th>编号</th><th>坯批釉系</th><th>工艺釉系</th><th>窑位</th><th>状态</th></tr>" +
    rows
      .map(
        (r) =>
          `<tr><td>${r.编号}</td><td>${r.坯批釉系 || "—"}</td><td>${r.工艺釉系 || "—"}</td><td>${r.窑位}</td><td>${r.状态}</td></tr>`
      )
      .join("");
  root.appendChild(table);
  const pre = document.createElement("pre");
  pre.className = "card";
  // 脏釉轨独立呈现，本线不并查
  pre.textContent = JSON.stringify(
    (影们 || []).map((x) => ({ 票号: x.票号, 拒因: x.拒因 })),
    null,
    2
  );
  root.appendChild(pre);
}
export function meta_loads() {
  return { key: "loads", title: "入窑", product: "窑火台" };
}
