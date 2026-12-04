import Sidebar from "@/components/navbar/sidebar";
import { LayoutProps } from '@/types';

export default function DashboardLayout({ children }: LayoutProps) {
  // min-h-full : le fond suit le contenu quand la page dépasse la hauteur de l'écran
  return (
    <div className="min-h-full dark:bg-[#111827]">
      <div className="hidden h-full md:flex md:w-72 md:flex-col md:fixed md:inset-y-0 z-40 bg-[#111827] ">
        <Sidebar />
      </div>
      <main className="md:pl-72">
        {children}
      </main>
    </div>
  );
}
