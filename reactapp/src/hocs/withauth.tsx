import { useRouter } from 'next/navigation';
import React, { useEffect, ComponentType } from 'react';
import { WithAuthProps } from '@/types';
import { useAuthFetch } from '@/hooks/useAuthFetch';

export default function withAuth<P extends WithAuthProps>(WrappedComponent: ComponentType<P>) {
  const WithAuthComponent = (props: P) => {
    const Router = useRouter();
    const authFetch = useAuthFetch();

    useEffect(() => {
      const checkTokenValidity = async () => {
        try {
          // Tente de récupérer les informations de l'utilisateur pour valider la session
          const result = await authFetch(
            `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/users/me`,
            { method: 'GET' }
          );

          // Si le résultat est null, authFetch a géré une erreur 401 et redirigé
          if (result === null) {
            Router.replace('/sign-in');
          }
        } catch (error) {
          Router.replace('/sign-in');
        }
      };

      checkTokenValidity();
    }, [Router, authFetch]);

    return <WrappedComponent {...props} />;
  };

  WithAuthComponent.displayName = `WithAuth(${getDisplayName(WrappedComponent)})`;

  return WithAuthComponent;
};

function getDisplayName(WrappedComponent: ComponentType<any>) {
  return WrappedComponent.displayName || WrappedComponent.name || 'Component';
}
