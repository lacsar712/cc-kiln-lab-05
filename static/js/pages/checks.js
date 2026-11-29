// 贯验辅助
export function checkPayload(form) {
  return {
    编号: form.编号,
    入窑编号: form.入窑编号,
    硬度: Number(form.硬度),
    色差: Number(form.色差),
  };
}

// 同口径门槛：与后端 贯验服.硬度门槛() 一致，取工艺与窑规的大者
export function 硬度门槛(工艺, 窑规最低硬度) {
  return Math.max(Number(工艺.最低硬度 || 0), Number(窑规最低硬度 || 0));
}

export async function render_checks(root, api) {
  const [rows, 工艺列, 窑规行] = await Promise.all([
    api("/api/贯验"), api("/api/工艺"), api("/api/窑规"),
  ]);
  const 工图 = Object.fromEntries(工艺列.map((g) => [g.编号, g]));
  const 窑规硬 = Number((窑规行.find((r) => r.键 === "最低硬度") || {}).值 || 0);
  root.innerHTML = "";
  const pre = document.createElement("pre");
  pre.className = "card";
  const 带门槛 = rows.map((r) => {
    const 工 = 工图[r.入窑编号] || {};
    const 门槛 = 硬度门槛(工, 窑规硬);
    return { ...r, 门槛, 硬度不符: Number(r.硬度) < 门槛 };
  });
  pre.textContent = JSON.stringify(带门槛, null, 2);
  root.appendChild(pre);
}
export function meta_checks() {
  return { key: "checks", title: "贯验", product: "窑火台" };
}
