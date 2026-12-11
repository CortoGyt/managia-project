"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { Card } from "@/components/ui/Card";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import type { Organisme } from "./types";

interface Props {
  organisations: Organisme[];
  organismeChoisi: string | null;
  onChoisir: (organismeId: string) => void;
}

/** Liste déroulante avec recherche pour choisir l'organisme (SuperAdmin). */
export function SelecteurOrganisme({ organisations, organismeChoisi, onChoisir }: Props) {
  const [ouvert, setOuvert] = useState(false);
  const [recherche, setRecherche] = useState("");

  const terme = recherche.toLowerCase();
  const visibles = organisations.filter(
    (org) => org.nom.toLowerCase().includes(terme) || org.adresse?.toLowerCase().includes(terme)
  );

  const choisir = (organismeId: string) => {
    setOuvert(false);
    setRecherche("");
    onChoisir(organismeId);
  };

  return (
    <Card className="p-4 bg-card border border-border">
      <div className="space-y-3">
        <label className="text-sm font-semibold text-foreground">
          Sélectionner un organisme
        </label>

        <DropdownMenu open={ouvert} onOpenChange={setOuvert}>
          <DropdownMenuTrigger asChild>
            <button className="w-full px-4 py-2 border rounded-lg text-left bg-background hover:bg-muted flex items-center justify-between">
              <span className="text-sm">
                {organisations.find((o) => o._id === organismeChoisi)?.nom || "Sélectionner un organisme"}
              </span>
              <ChevronDown className={`h-4 w-4 transition-transform ${ouvert ? 'rotate-180' : ''}`} />
            </button>
          </DropdownMenuTrigger>

          <DropdownMenuContent className="w-[--radix-dropdown-menu-trigger-width] max-h-96 overflow-y-auto p-0">
            {/* Champ de recherche */}
            <div className="p-3 border-b sticky top-0 bg-popover">
              <input
                type="text"
                placeholder="Rechercher un organisme..."
                value={recherche}
                onChange={(e) => setRecherche(e.target.value)}
                onKeyDown={(e) => e.stopPropagation()}
                className="w-full px-3 py-2 border rounded text-sm bg-background text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>

            {/* Liste des organismes */}
            {visibles.map((org) => (
              <DropdownMenuItem
                key={org._id}
                onClick={() => choisir(org._id)}
                className={`flex-col items-start px-4 py-2 cursor-pointer ${
                  organismeChoisi === org._id
                    ? "bg-primary/10 border-l-4 border-l-primary"
                    : ""
                }`}
              >
                <p className="text-sm font-medium">{org.nom}</p>
                {org.adresse && (
                  <p className="text-xs text-muted-foreground">{org.adresse}</p>
                )}
                {org.ville && (
                  <p className="text-xs text-muted-foreground">{org.ville}</p>
                )}
              </DropdownMenuItem>
            ))}

            {visibles.length === 0 && (
              <p className="text-center text-sm text-muted-foreground py-4">
                Aucun organisme trouvé
              </p>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </Card>
  );
}
