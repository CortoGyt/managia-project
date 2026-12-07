"use client";

import React from "react";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/input";
import { User } from "@/types";
import LigneUtilisateur, { PropsCommunesLigne } from "./ligne-utilisateur";

interface TableauUtilisateursProps extends PropsCommunesLigne {
  users: User[];
  // La recherche reste dans le parent : le tableau est démonté à chaque rechargement de la liste
  userSearch: string;
  setUserSearch: (valeur: string) => void;
}

const TableauUtilisateurs: React.FC<TableauUtilisateursProps> = ({ users, userSearch, setUserSearch, ...propsLigne }) => {
  const query = userSearch.toLowerCase();
  const filteredUsers = users.filter((user) => (
    user.email?.toLowerCase().includes(query) ||
    user.nom?.toLowerCase().includes(query) ||
    user.prenom?.toLowerCase().includes(query) ||
    user.matricule?.toLowerCase().includes(query)
  ));

  return (
    <Card className="overflow-hidden">
      <div className="p-4 border-b">
        <Input
          type="text"
          placeholder="Rechercher (email, nom, prénom, matricule)"
          value={userSearch}
          onChange={(e) => setUserSearch(e.target.value)}
          className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
        />
      </div>
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead className="bg-gray-100 dark:bg-gray-900 border-b">
            <tr>
              <th className="px-6 py-3 text-left text-sm font-semibold">Email</th>
              <th className="px-6 py-3 text-left text-sm font-semibold">Matricule</th>
              <th className="px-6 py-3 text-left text-sm font-semibold">Rôles</th>
              <th className="px-6 py-3 text-left text-sm font-semibold">Organisme</th>
              <th className="px-6 py-3 text-left text-sm font-semibold">Groupes</th>
              <th className="px-6 py-3 text-left text-sm font-semibold">Statut</th>
              <th className="px-6 py-3 text-left text-sm font-semibold">Actions</th>
            </tr>
          </thead>
          <tbody>
            {filteredUsers.map((user) => (
              <LigneUtilisateur key={user.email} user={user} {...propsLigne} />
            ))}
            {filteredUsers.length === 0 && (
              <tr>
                <td colSpan={7} className="px-6 py-4 text-sm text-gray-500 text-center">
                  Aucun utilisateur ne correspond à la recherche
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  );
};

export default TableauUtilisateurs;
