// 窑规辅助
export function rulePairs(rows) {
  return Object.fromEntries(rows.map((r) => [r.键, r.值]));
}
export async function render_rules(root, api) {
  const [rows, 差额账, 等硬] = await Promise.all([
    api("/api/窑规"), api("/api/硬度差额账"), api("/api/等硬贯验集"),
  ]);
  root.innerHTML = "";
  const pre = document.createElement("pre");
  pre.className = "card";
  pre.textContent = JSON.stringify(
    {
      窑规: rulePairs(rows),
      硬度不符旁注: 差额账,
      等硬贯验集条数: 等硬.length,
    },
    null,
    2
  );
  root.appendChild(pre);
}
export function meta_rules() {
  return { key: "rules", title: "窑规", product: "窑火台" };
}
