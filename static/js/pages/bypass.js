// 旁路匣辅助
export function bypassReasonOk(reason) {
  return Boolean(String(reason || "").trim());
}
export async function render_bypass(root, api) {
  const [rows, 影] = await Promise.all([
    api("/api/旁路"), api("/api/硬度差额账"),
  ]);
  root.innerHTML = "";
  const table = document.createElement("table");
  table.className = "table";
  table.innerHTML = "<tr><th>编号</th><th>入窑</th><th>原因</th><th>状态</th></tr>" +
    rows.map((r) => `<tr><td>${r.编号}</td><td>${r.入窑编号}</td><td>${r.原因}</td><td>${r.状态}</td></tr>`).join("");
  root.appendChild(table);
  const pre = document.createElement("pre");
  pre.className = "card";
  // 匣钵旁路账册第二轨：硬度差额影，与正式出窑检零增分开
  pre.textContent = JSON.stringify({ 硬度差额影: 影 }, null, 2);
  root.appendChild(pre);
}
export function meta_bypass() {
  return { key: "bypass", title: "旁路", product: "窑火台" };
}
