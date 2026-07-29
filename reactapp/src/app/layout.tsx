import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import './globals.css';
import { ThemeProvider } from '@/components/darkmode/theme-provider';
import { UserProvider } from '@/components/user/UserContext';
import { AvailableModelsProvider } from '@/components/providers/AvailableModelsContext';
import { LayoutProps } from '@/types';
import { PromptProvider } from '@/src/hooks/PromptContext';
import { QueryProvider } from '@/components/providers/QueryProvider';

const inter = Inter({ subsets: ['latin'] });

export const metadata: Metadata = {
  title: 'AI Explorer by ManagIA',
  description: 'AI Explorer',
};

export default function RootLayout({ children }: LayoutProps) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <title>AI Explorer</title>
      </head>
      <body className={inter.className}>
        <ThemeProvider
          attribute={'class'}
          defaultTheme="light"
          enableSystem={true}
          disableTransitionOnChange
        >
          <QueryProvider>
            <UserProvider>
              <AvailableModelsProvider>
                <PromptProvider>
                  {children}
                </PromptProvider>
              </AvailableModelsProvider>
            </UserProvider>
          </QueryProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
