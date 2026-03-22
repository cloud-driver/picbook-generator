import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PicBook Generator",
  description: "AI 電子繪本生成器",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="zh-TW">
      <body className="bg-gray-50 min-h-screen">{children}</body>
    </html>
  );
}
