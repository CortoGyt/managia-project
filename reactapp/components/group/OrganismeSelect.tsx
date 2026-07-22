'use client';

import React, { useState, useRef, useEffect } from 'react';
import { Organisme } from '@/hooks/useOrganismes';

interface OrganismeSelectProps {
  organismes: Organisme[];
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  isLoading?: boolean;
  placeholder?: string;
}

export const OrganismeSelect: React.FC<OrganismeSelectProps> = ({
  organismes,
  value,
  onChange,
  disabled = false,
  isLoading = false,
  placeholder = 'Search and select organization...',
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [searchInput, setSearchInput] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);

  // Filter organisations based on search input (case-insensitive substring match)
  const filtered = organismes.filter((org) =>
    (org.nom || org.name || 'Sans nom').toLowerCase().includes(searchInput.toLowerCase())
  );

  // Get the display text for the selected value
  const selectedOrg = organismes.find((org) => org._id === value);
  const displayText = selectedOrg ? `${selectedOrg.nom || selectedOrg.name || 'Sans nom'} (${selectedOrg._id})` : '';

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleSelect = (orgId: string) => {
    onChange(orgId);
    setIsOpen(false);
    setSearchInput('');
  };

  if (disabled) {
    return (
      <div className="w-full px-3 py-2 border dark:border-gray-600 rounded text-sm bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
        {displayText || '—'}
      </div>
    );
  }

  return (
    <div ref={containerRef} className="relative w-full">
      <input
        type="text"
        placeholder={placeholder}
        value={isOpen ? searchInput : displayText}
        onChange={(e) => {
          setSearchInput(e.target.value);
          setIsOpen(true);
        }}
        onFocus={() => setIsOpen(true)}
        disabled={isLoading}
        className="w-full px-3 py-2 border dark:border-gray-600 rounded text-sm dark:bg-gray-700 dark:text-white disabled:opacity-50 disabled:cursor-not-allowed"
      />

      {isOpen && (
        <div className="absolute top-full left-0 right-0 mt-1 border dark:border-gray-600 rounded shadow-lg bg-white dark:bg-gray-700 z-50 max-h-64 overflow-y-auto">
          {isLoading ? (
            <div className="px-3 py-2 text-sm text-gray-600 dark:text-gray-400">
              Loading organisations...
            </div>
          ) : filtered.length === 0 ? (
            <div className="px-3 py-2 text-sm text-gray-600 dark:text-gray-400">
              No organisations found
            </div>
          ) : (
            filtered.map((org) => (
              <button
                key={org._id}
                type="button"
                onClick={() => handleSelect(org._id)}
                className={`w-full text-left px-3 py-2 text-sm hover:bg-blue-50 dark:hover:bg-gray-600 ${
                  value === org._id
                    ? 'bg-blue-100 dark:bg-blue-900 text-blue-900 dark:text-blue-100 font-medium'
                    : 'text-gray-900 dark:text-gray-100'
                }`}
              >
                {org.nom} ({org._id})
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
};
