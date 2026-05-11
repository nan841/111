export async function createTikTokTask(handlesText, videoLimit = 20) {
  const resp = await fetch("http://127.0.0.1:9527/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      handles_text: handlesText,
      video_limit: videoLimit,
      export_excel: true,
      save_per_handle_json: true,
      save_summary_json: true,
    }),
  });

  if (!resp.ok) {
    throw new Error(`创建任务失败: ${resp.status}`);
  }

  return resp.json();
}

export async function getTikTokTask(taskId) {
  const resp = await fetch(`http://127.0.0.1:9527/api/tasks/${taskId}`);
  if (!resp.ok) {
    throw new Error(`查询任务失败: ${resp.status}`);
  }
  return resp.json();
}

export async function pollTikTokTask(taskId, interval = 1000) {
  while (true) {
    const data = await getTikTokTask(taskId);
    if (data.status === "done") return data;
    if (data.status === "failed") throw new Error(data.error || "任务失败");
    await new Promise((resolve) => setTimeout(resolve, interval));
  }
}
