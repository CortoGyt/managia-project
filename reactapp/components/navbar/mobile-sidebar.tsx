"use client";

import {Button} from "@/components/ui/button";
import {Menu} from "lucide-react";
import {
    Sheet,
    SheetTrigger,
    SheetContent,
    SheetTitle,
    SheetDescription,
} from "@/components/ui/sheet";
import Sidebar from "@/components/navbar/sidebar";


const MobileSidebar = () => {
    return (
        <Sheet>
            <SheetTrigger asChild>
                <Button variant="ghost" size="icon" className="md:hidden">
                    <Menu />
                </Button>
            </SheetTrigger>
            <SheetContent side="left" className="p-0">
                <SheetTitle className="sr-only">Menu de navigation</SheetTitle>
                <SheetDescription className="sr-only">
                    Navigation principale de l'application
                </SheetDescription>
                <Sidebar />
            </SheetContent>
        </Sheet>
    );
}

export default MobileSidebar;
