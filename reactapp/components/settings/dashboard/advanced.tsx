"use client";

import React from 'react';

const Advanced = () => {
  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h2 className="text-2xl font-bold text-black dark:text-white">Paramètres Avancés</h2>
        <p className="text-sm text-gray-600 dark:text-gray-400">
          Configuration avancée du système
        </p>
      </div>

      <div className="p-6 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg">
        <p className="text-gray-600 dark:text-gray-400">
          Aucun paramètre avancé à afficher pour le moment.
        </p>
      </div>
    </div>
  );
};

export default Advanced;
