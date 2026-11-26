import * as z from 'zod';

// zod 4 teste, à la première création d'un schéma, si le navigateur autorise Function("")
// pour compiler ses vérifications. Notre politique de sécurité (CSP) interdit cet appel :
// le navigateur le refuse, zod bascule alors sur sa méthode normale, mais un message
// d'erreur apparaît dans la console. Ce réglage dit à zod de ne pas essayer : le résultat
// des vérifications est identique, sans message.
z.config({ jitless: true });
