"use client";

import Link from "next/link";
import Image from "next/image";
import { Montserrat } from "next/font/google";
import { cn } from "@/lib/utils";
import { ServerCog, Files, LayoutDashboardIcon, MessageSquare, Settings, Clapperboard, Camera, Zap, Users } from "lucide-react";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { useUser } from "@/components/user/UserContext";

const montserrat = Montserrat({ weight: "600", subsets: ["latin"] });

interface Route {
    label: string;
    href: string;
    icon: any;
    color: string;
    adminOnly?: boolean;
}

const routes: Route[] = [
    {
        label: "Dashboard",
        href: "/dashboard",
        icon: LayoutDashboardIcon,
        color: "text-sky-500",
    },
    {
        label: "Conversation",
        href: "/conversation",
        icon: MessageSquare,
        color: "text-violet-500",
    },
    {
        label: "ML Tools",
        href: "/mltools",
        icon: ServerCog,
        color: "text-green-500",
    },
    {
        label: "Image Generator",
        href: "/imagegenerator",
        icon: Camera,
        color: "text-blue-500",
    },
    {
        label: "Video Generator",
        href: "/videogenerator",
        icon: Clapperboard,
        color: "text-orange-500",
    },
    {
        label: "Usage",
        href: "/usage",
        icon: Zap,
        color: "text-yellow-500",
    },
    {
        label: "Docs",
        href: "/documentations",
        icon: Files,
        color: "text-pink-500",
    },
    {
        label: "Users Management",
        href: "/users-management",
        icon: Users,
        color: "text-blue-500",
        adminOnly: true,
    },
    {
        label: "Settings",
        href: "/settings",
        icon: Settings,
        color: "text-red-500",
    },
];

const Sidebar = () => {
    const pathname = usePathname();
    const [mounted, setMounted] = useState(false);
    const { user } = useUser();

    useEffect(() => {
        setMounted(true);
    }, []);

    if (!mounted) return null;

    // Filter routes based on user role
    const visibleRoutes = routes.filter(route => {
        if (route.adminOnly) {
            return user?.roles?.some(role => 
                ["SuperAdmin", "Admin", "Formateur"].includes(role)
            );
        }
        return true;
    });

    return (
        <div className="space-y-4 py-4 flex flex-col h-full" style={{ backgroundColor: 'var(--sidebar-background)', color: 'var(--foreground)' }}>
            <div className="sidebar__header">
                <Link href="/dashboard" className="flex items-center justify-center mb-14">
                    <div className="relative p-2">
                        <div className="block dark:hidden">
                            <Image
                                alt="Logo Light"
                                src="/aiexplorerwhite.png"
                                width={250}
                                height={50}
                                layout="fixed"
                            />
                        </div>
                        <div className="hidden dark:block">
                            <Image
                                alt="Logo Dark"
                                src="/aiexplorerblack.png"
                                width={250}
                                height={50}
                                layout="fixed"
                            />
                        </div>
                    </div>
                </Link>
                <div className="space-y-1 mt-[30%]">
                    {visibleRoutes.map((route) => (
                        <Link
                        href={route.href}
                        key={route.href}
                        className={cn(
                            "group flex items-center p-3 w-full hover:text-black font-medium cursor-pointer hover:bg-gray-200 dark:hover:bg-gray-200 transition",
                            pathname === route.href ? "bg-white dark:bg-[#111827] dark:border-xl-white" : ""
                        )}
                    >
                        <route.icon className={cn("w-5 h-5 mr-2", route.color)} />
                        <span className={pathname === route.href ? "text-black  dark:text-white" : "text-white dark:text-black"}>{route.label}</span>
                    </Link>
                    ))}
                </div>
            </div>
        </div>
    );
};

export default Sidebar;

