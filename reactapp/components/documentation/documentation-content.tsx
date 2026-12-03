import { useMemo, useState } from "react";
import { Heading } from "@/components/format/heading";
import { Files } from "lucide-react";
import { Card } from "@/components/ui/Card";
import useFetchDocumentation from "@/components/documentation/documentation-fetch";
import { DocumentationNavigation } from "@/components/documentation/documentation-navbar";

export const DocumentationContent = () => {
  const [categorieChoisie, setCategorieChoisie] = useState<string | null>(null);

  const { docs, error } = useFetchDocumentation();

  // Catégories dans l'ordre où elles apparaissent dans les données
  const categories = useMemo(() => {
    const vues: string[] = [];
    for (const doc of docs) {
      if (!vues.includes(doc.categorie)) vues.push(doc.categorie);
    }
    return vues;
  }, [docs]);

  const docsAffiches = categorieChoisie
    ? docs.filter((doc) => doc.categorie === categorieChoisie)
    : docs;

  return (
    <div>
      <Heading
        title={"Documentations"}
        description={"Documentation officielle des technologies utilisées par ManagIA, pour les développeurs qui travaillent sur le code."}
        icon={Files}
        iconColor={"text-pink-500"}
      />

      <DocumentationNavigation
        categories={categories}
        categorieChoisie={categorieChoisie}
        onCategorySelect={setCategorieChoisie}
      />

      {error && <p className="px-7 mt-5 text-red-500">{error}</p>}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mt-5 p-7 pb-20 bg-white dark:bg-[#111827]">
        {docsAffiches.map((link) => (
          <a href={link.url} target="_blank" rel="noopener noreferrer" key={link.url} className="block">
            <Card
              className="bg-[#111827] dark:border-white/10 rounded-lg text-white shadow-lg dark:shadow-foreground/5 p-4 hover:text-black hover:bg-gradient-to-r from-blue-500 to-emerald-600 transition-colors duration-300"
            >
              <div className="flex items-center gap-x-2">
                <div>
                  <h3 className="text-lg font-bold text-white p-2">
                    {link.title}
                  </h3>
                </div>
              </div>
              <p className="mt-2 text-sm text-white p-2">
                {link.description}
              </p>
            </Card>
          </a>
        ))}
      </div>

      <div className="pb-20 bg-white dark:bg-[#111827]">
        <div className="flex items-center justify-center">
          <div>
            <h3 className="flex justify-center dark:text-white text-lg font-semibold text-black">
              ManagIA
            </h3>
            <p className="text-sm font-semibold text-black dark:text-white">
              © 2026 ManagIA, Inc. Tous droits réservés.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
