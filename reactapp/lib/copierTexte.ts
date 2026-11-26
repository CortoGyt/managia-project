/**
 * Copie un texte dans le presse-papiers et indique si la copie a réussi.
 *
 * `navigator.clipboard` n'existe que dans un contexte sécurisé (HTTPS ou localhost) : sur une page
 * servie en HTTP simple, il est absent. Dans ce cas, ou si le navigateur refuse, la fonction recopie
 * le texte dans un champ temporaire invisible et utilise `document.execCommand("copy")`, qui
 * fonctionne aussi en HTTP. Elle ne lève jamais d'exception : à l'appelant d'afficher un message
 * si le résultat est `false`.
 */
const copierParChampTemporaire = (texte: string): boolean => {
  if (typeof document === 'undefined') {
    return false;
  }
  const elementActif = document.activeElement as HTMLElement | null;
  const champ = document.createElement('textarea');
  champ.value = texte;
  champ.setAttribute('readonly', '');
  champ.style.position = 'fixed';
  champ.style.top = '0';
  champ.style.left = '0';
  champ.style.opacity = '0';
  document.body.appendChild(champ);
  champ.focus();
  champ.select();
  champ.setSelectionRange(0, texte.length);
  let reussi = false;
  try {
    reussi = document.execCommand('copy');
  } catch {
    reussi = false;
  }
  document.body.removeChild(champ);
  elementActif?.focus();
  return reussi;
};

export const copierTexte = async (texte: string): Promise<boolean> => {
  if (typeof navigator !== 'undefined' && navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(texte);
      return true;
    } catch {
      // Refus du navigateur (autorisation, page sans focus) : on essaie le repli ci-dessous
    }
  }
  return copierParChampTemporaire(texte);
};
