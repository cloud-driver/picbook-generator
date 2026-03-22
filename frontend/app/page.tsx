export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-8">
      <h1 className="text-4xl font-bold text-gray-800 mb-4">
        📚 PicBook Generator
      </h1>
      <p className="text-gray-500 text-lg mb-8">
        AI 電子繪本生成器 — Phase 1 骨架確認中
      </p>
      <div className="bg-white rounded-2xl shadow p-6 w-full max-w-md">
        <HealthStatus />
      </div>
    </main>
  );
}

async function HealthStatus() {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  let data: Record<string, unknown> | null = null;

  try {
    const res = await fetch(`${apiUrl}/health`, { cache: "no-store" });
    data = await res.json();
  } catch {
    data = null;
  }

  if (!data) {
    return (
      <p className="text-red-500 text-center">⚠️ 無法連線後端，請確認服務是否啟動</p>
    );
  }

  const services = data.services as Record<string, string>;

  return (
    <div className="space-y-3">
      <h2 className="font-semibold text-gray-700">系統狀態</h2>
      {Object.entries(services).map(([name, status]) => (
        <div key={name} className="flex items-center justify-between">
          <span className="text-gray-600 capitalize">{name}</span>
          <span
            className={`px-3 py-1 rounded-full text-sm font-medium ${
              status === "online"
                ? "bg-green-100 text-green-700"
                : "bg-red-100 text-red-600"
            }`}
          >
            {status === "online" ? "✅ 上線" : "❌ 離線"}
          </span>
        </div>
      ))}
      <div className="pt-2 border-t text-xs text-gray-400">
        Storage: {data.storage as string}
      </div>
    </div>
  );
}
