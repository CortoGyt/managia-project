"use client"

import {
Card,
CardContent,
CardHeader,
CardFooter,
} from "@/components/ui/Card";
import AuthHeader from "./auth-header";
import BackButton from "./back-button";
import Image from "next/image";
import { CardWrapperProps } from "@/types";


const CardWrapper = ({label, title, backButtonHref, backButtonLabel, children}: CardWrapperProps) => {
  return (
    <Card className="w-[500px] shadow-md bg-white dark:bg-gray-900">
        <CardHeader className={''}>
            <Image
                      alt="Logo"
                      src="/aiexplorerblack.png"
                        width={250}
                        height={100}
                      className={'justify-center mx-auto p-2 m-2 block dark:hidden'}
                  />
            <Image
                      alt="Logo"
                      src="/aiexplorerwhite.png"
                        width={250}
                        height={100}
                      className={'justify-center mx-auto p-2 m-2 hidden dark:block'}
                  />
            <AuthHeader label={label} title={title}/>
        </CardHeader>
        <CardContent>
            {children}
        </CardContent>
        <CardFooter>
            <BackButton label={backButtonLabel} href={backButtonHref} />
        </CardFooter>
    </Card>
  )
}

export default CardWrapper
