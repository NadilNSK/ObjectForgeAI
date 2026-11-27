import type { Metadata } from 'next';
import { Inter, Space_Grotesk } from 'next/font/google';
import './globals.css';
import QueryProvider from '@/providers/QueryProvider';
import Navbar from '@/components/navigation/Navbar';

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
  display: 'swap',
});

const spaceGrotesk = Space_Grotesk({
  subsets: ['latin'],
  variable: '--font-space-grotesk',
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'ObjectForge AI — Multimodal 3D Reconstruction & Asset Generation Platform',
  description:
    'General-purpose platform converting photographs, multi-view image sets, and videos of physical objects into editable, production-grade 3D assets.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`dark ${inter.variable} ${spaceGrotesk.variable}`}>
      <body className="min-h-screen bg-background text-foreground antialiased flex flex-col font-sans">
        <QueryProvider>
          <Navbar />
          <main className="flex-1 flex flex-col overflow-hidden">{children}</main>
        </QueryProvider>
      </body>
    </html>
  );
}
