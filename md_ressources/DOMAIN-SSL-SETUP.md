# Guide de configuration du domaine et du SSL

## État actuel

- **Déploiement** : HTTP uniquement, sur l'adresse IP `16.192.3.43`
- **Raison** : Aucun domaine n'est enregistré pour le moment
- **Lorsque tout sera prêt** : Ce guide montre comment migrer vers HTTPS avec un domaine

---

## Étape 1 : Prérequis

Avant de configurer le domaine et le SSL, vous aurez besoin de :

1. ✅ **Nom de domaine** (par exemple `app.yourdomain.com`)
2. ✅ **Certificat SSL**
   - Option A : Gratuit avec Let's Encrypt
   - Option B : Certificat SSL acheté
3. ✅ **Enregistrements DNS** pointant vers l'IP EC2 `16.192.3.43`
4. ✅ **Adresse e-mail** pour Let's Encrypt (si vous utilisez des certificats gratuits)

---

## Étape 2 : Enregistrer le domaine et configurer le DNS

### Exemple avec Route53 (AWS)

```bash
# Dans AWS Route53, créer un enregistrement A :
Name:  app.yourdomain.com
Type:  A
Value: 16.192.3.43
TTL:   300 (ou plus)
```

### Exemple avec d'autres fournisseurs (GoDaddy, Namecheap, etc.)

```
A Record:
Hostname: app.yourdomain.com
Points to: 16.192.3.43
```

**Attendez la propagation DNS (5 à 30 minutes) :**

```bash
# Sur EC2, vérifier que le DNS fonctionne :
nslookup app.yourdomain.com
# Doit renvoyer : 16.192.3.43
```

---

## Étape 3 : Mettre à jour la configuration de l'application

L'adresse IP est écrite en dur à plusieurs endroits : le `.env` du serveur, le déploiement automatique (qui réécrit
`APP_ENV`, `HTTPS_ENABLED` et `ALLOWED_ORIGINS` à chaque déploiement), l'URL de l'API compilée dans le front, un
script de contrôle, une valeur par défaut du code et un script d'aide. Cette commande les retrouve tous :

```bash
git grep -n "16.192.3.43" -- . ':!*.md'
```

### 3a. Se connecter en SSH à EC2 et modifier le fichier .env

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

cd ~/managia-project

# Ajouter FRONTEND_BASE_URL dans le .env de l'API
nano fastApiProject/.env
```

```ini
# À AJOUTER (la variable n'existe pas aujourd'hui : sans elle, l'application utilise l'adresse IP par défaut) :
FRONTEND_BASE_URL=https://app.yourdomain.com
```

Ne modifiez ni `APP_ENV`, ni `HTTPS_ENABLED`, ni `ALLOWED_ORIGINS` dans ce fichier : le déploiement les supprime et
les réécrit à chaque fois (voir 3b). L'autre fichier `~/managia-project/.env` (à la racine) ne contient que les
variables lues par `docker-compose.yml` : il n'est pas concerné.

### 3b. Modifier le déploiement automatique

À chaque déploiement, `.github/workflows/deployment_prod.yml` supprime puis réécrit `APP_ENV`, `HTTPS_ENABLED` et
`ALLOWED_ORIGINS` dans `fastApiProject/.env` du serveur. Dans le dépôt, remplacez la ligne `printf` (et le
commentaire qui explique `HTTPS_ENABLED=false`, quelques lignes plus haut) :

```
# Modifier DE :
printf 'APP_ENV=prod\nHTTPS_ENABLED=false\nALLOWED_ORIGINS=http://16.192.3.43\n'

# Modifier VERS :
printf 'APP_ENV=prod\nHTTPS_ENABLED=true\nALLOWED_ORIGINS=https://app.yourdomain.com,https://www.app.yourdomain.com\n'
```

- Sans la modification d'`ALLOWED_ORIGINS`, l'API refuse les requêtes du site (CORS) après le prochain déploiement.
- Sans `HTTPS_ENABLED=true`, le cookie de connexion n'est pas marqué `Secure` : il pourrait être envoyé en clair.
- Inversement, avec `HTTPS_ENABLED=true`, le cookie n'est envoyé qu'en HTTPS : le certificat et la configuration
  nginx (étapes 4 à 6) doivent donc être en place **avant** ce déploiement, sinon plus personne ne peut se connecter.

### 3c. Modifier l'URL de l'API du front

Dans `docker-compose.yml`, service `reactapp`, argument de build :

```yaml
args:
  - NEXT_PUBLIC_API_BASE_URL=https://app.yourdomain.com/api
```

Cette valeur est compilée dans l'image du front : elle ne prend effet qu'après un nouveau build, que le
déploiement automatique effectue.

### 3d. Mettre à jour le script de contrôle, la valeur par défaut et le script d'aide

- `fastApiProject/scripts/prod-safety-check.sh` (ligne 67) : le `grep -q "NEXT_PUBLIC_API_BASE_URL=http://16.192.3.43/api"`
  doit chercher la nouvelle URL, sinon le contrôle échoue.
- `fastApiProject/app/services/user_service.py` (ligne 65) : valeur par défaut de `FRONTEND_BASE_URL`.
- `fastApiProject/scripts/generate_signup_link.py` (lignes 103, 156, 165 et 167) : adresses de repli.

---

## Étape 4 : Configurer le certificat SSL

### Option A : Let's Encrypt (gratuit et recommandé)

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

# Installer Certbot
sudo apt update
sudo apt install -y certbot

# Créer le dossier lu par nginx (ignoré par git : /certificates/ est dans le .gitignore)
mkdir -p ~/managia-project/certificates

# Générer le certificat. Le mode standalone a besoin du port 80 : --pre-hook et --post-hook arrêtent puis
# relancent nginx (le site est coupé quelques secondes), --deploy-hook copie les fichiers dans le dossier lu par nginx.
sudo certbot certonly --standalone \
  -d app.yourdomain.com \
  -d www.app.yourdomain.com \
  --email your-email@example.com \
  --agree-tos \
  --non-interactive \
  --pre-hook "docker compose -f /home/ubuntu/managia-project/docker-compose.yml stop nginx" \
  --deploy-hook "cp /etc/letsencrypt/live/app.yourdomain.com/fullchain.pem /etc/letsencrypt/live/app.yourdomain.com/privkey.pem /home/ubuntu/managia-project/certificates/ && chown ubuntu:ubuntu /home/ubuntu/managia-project/certificates/*.pem" \
  --post-hook "docker compose -f /home/ubuntu/managia-project/docker-compose.yml start nginx"

# Les certificats sont dans /etc/letsencrypt/live/app.yourdomain.com/ et leurs copies dans ~/managia-project/certificates/
```

Certbot enregistre ces trois options et les rejoue à chaque renouvellement automatique : les certificats copiés
restent donc à jour. Les chemins sont absolus car `sudo` change le dossier personnel (`~`).

### Option B : Certificat SSL existant

Si vous disposez d'un certificat acheté :

```bash
# Copier les fichiers sur EC2
scp -i ~/.ssh/managia-ec2.pem \
  /path/to/certificate.crt \
  ubuntu@16.192.3.43:~/managia-project/certificates/fullchain.pem

scp -i ~/.ssh/managia-ec2.pem \
  /path/to/private.key \
  ubuntu@16.192.3.43:~/managia-project/certificates/privkey.pem
```

---

## Étape 5 : Configurer Nginx pour HTTPS

Le fichier `nginx/conf.d/default.conf` est versionné et déployé par `git pull` : modifiez-le dans le dépôt, pas sur
le serveur (le déploiement s'arrête si le serveur contient des modifications locales). Il se termine par un bloc SSL
commenté, à remplacer.

Conservez les trois `upstream` en haut du fichier et le bloc `listen 8080` (Uptime Kuma, accessible par tunnel SSH :
il n'a pas besoin de changer). Remplacez le bloc `server { listen 80; ... }` qui sert le site par ces deux blocs, et
supprimez le bloc SSL commenté en bas du fichier.

Le bloc HTTPS reprend à l'identique les en-têtes de sécurité et la CSP du bloc actuel du port 80 : si vous modifiez
ces lignes un jour, modifiez-les à cet endroit.

```nginx
# HTTP : redirection vers HTTPS
server {
    listen 80;
    server_name app.yourdomain.com www.app.yourdomain.com;

    server_tokens off;

    return 301 https://$host$request_uri;
}

# HTTPS : le site
server {
    listen 443 ssl;
    http2 on;
    server_name app.yourdomain.com www.app.yourdomain.com;

    # Masque la version de nginx dans les réponses et les pages d'erreur
    server_tokens off;

    # En-têtes de sécurité, envoyés aussi sur les réponses d'erreur
    add_header X-Frame-Options "DENY" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    # CSP bloquante : le navigateur refuse ce que la règle n'autorise pas.
    # 'unsafe-inline' : Next.js injecte des scripts de démarrage en ligne.
    add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; media-src 'self' blob: https:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'" always;
    # Une fois le HTTPS validé, envisager d'ajouter Strict-Transport-Security (HSTS).

    client_max_body_size 50M;
    proxy_read_timeout 120s;
    proxy_connect_timeout 10s;

    # Certificats (montés à l'étape 6)
    ssl_certificate /etc/nginx/certificates/fullchain.pem;
    ssl_certificate_key /etc/nginx/certificates/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # En-têtes transmis aux applications
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    # Remplace (et n'ajoute pas à) l'en-tête du client : l'API lit ainsi la vraie IP, non falsifiable
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;

    # Transmettre les cookies
    proxy_pass_header Set-Cookie;

    # FastAPI : le préfixe /api est retiré (le « / » final de proxy_pass est indispensable)
    location /api/ {
        proxy_pass http://fastapi/;
    }

    # React : tout le reste
    location / {
        proxy_pass http://reactapp;
    }
}
```

---

## Étape 6 : Monter les certificats SSL dans Docker

Dans `docker-compose.yml`, service `nginx`, remplacez la ligne commentée des certificats par :

```yaml
  nginx:
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf
      - ./nginx/conf.d/default.conf:/etc/nginx/conf.d/default.conf
      - ./certificates:/etc/nginx/certificates:ro
```

Le port 443 est déjà publié et l'image est fixée par empreinte : ne les modifiez pas. Ne montez pas directement
`/etc/letsencrypt/live/...` : ce dossier ne contient que des liens symboliques vers `archive/`, que le conteneur ne
sait pas suivre. C'est pourquoi les fichiers sont copiés dans `./certificates` (étape 4).

---

## Étape 7 : Redémarrer les conteneurs

Avant de pousser, vérifiez que les certificats existent sur le serveur (`ls ~/managia-project/certificates/`) :
sans eux, nginx ne démarre pas avec le bloc HTTPS et le site est coupé.

Le plus simple est de pousser les modifications des étapes 3, 5 et 6 sur la branche `prod` : le déploiement
automatique reconstruit et recrée les conteneurs. Pour appliquer à la main :

```bash
cd ~/managia-project

# Vérifier que le montage des certificats est pris en compte
docker compose config | grep certificates

# Recréer nginx (un simple « restart » ne relit pas docker-compose.yml)
docker compose up -d nginx

# Attendre le démarrage
sleep 3

# Vérifier la configuration, puis les journaux
docker exec nginx nginx -t
docker logs nginx | tail -10

# Tester HTTPS
curl -I https://app.yourdomain.com/api/health
# Doit renvoyer : HTTP/2 200

# Vérifier que les en-têtes de sécurité sont bien présents en HTTPS
curl -sI https://app.yourdomain.com/ | grep -i -E "x-frame-options|x-content-type-options|referrer-policy|content-security-policy"
# Doit afficher les quatre en-têtes
```

---

## Étape 8 : Vérifier le certificat SSL

```bash
# Consulter les détails du certificat
openssl s_client -connect app.yourdomain.com:443

# Ou utiliser des outils en ligne
https://www.ssllabs.com/ssltest/analyze.html?d=app.yourdomain.com
```

---

## Étape 9 : Mettre à jour l'environnement de développement local

Sur votre poste :

```bash
cd ~/AI-Education-Suite

# Remettre l'URL locale dans le .env de votre poste
nano fastApiProject/.env
# FRONTEND_BASE_URL=http://localhost:3000 (pour le développement local)
```

---

## Étape 10 : Renouvellement automatique (Let's Encrypt uniquement)

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

# Simuler un renouvellement (rejoue l'arrêt et le redémarrage de nginx ;
# la copie des fichiers n'a lieu que lors d'un vrai renouvellement)
sudo certbot renew --dry-run

# Le renouvellement automatique est normalement activé par défaut. Vérifier :
sudo systemctl list-timers | grep certbot
```

---

## Processus de renouvellement du certificat SSL

### Automatique (recommandé)

Les certificats Let's Encrypt se renouvellent automatiquement 30 jours avant leur expiration. Les options
`--pre-hook`, `--deploy-hook` et `--post-hook` de l'étape 4 arrêtent nginx, copient les nouveaux fichiers dans
`~/managia-project/certificates/` puis relancent nginx :

```bash
# Suivre les journaux de renouvellement
sudo journalctl -u certbot -f

# Consulter la date du prochain renouvellement
sudo certbot certificates
```

### Renouvellement manuel

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

# Renouveler les certificats arrivant à expiration (les hooks s'occupent de nginx et de la copie)
sudo certbot renew
```

---

## Dépannage

### 502 Bad Gateway avec HTTPS

```bash
# Vérifier la configuration nginx
docker exec nginx nginx -t

# Consulter les journaux d'erreurs nginx
docker logs nginx | grep error

# Vérifier que l'upstream est accessible (/health et non /api/health : nginx retire le préfixe /api/)
docker exec nginx curl http://fastapi:8000/health
```

### Certificat introuvable

```bash
# Vérifier le montage du volume de certificats
docker inspect nginx | grep -A 5 "Mounts"

# Vérifier que les fichiers existent dans le conteneur
docker exec nginx ls -la /etc/nginx/certificates/
```

### Échec de la négociation SSL (SSL handshake)

```bash
# Vérifier la version d'OpenSSL
openssl version

# Tester le certificat
openssl x509 -in ~/managia-project/certificates/fullchain.pem -text -noout
```

### Le DNS ne se résout pas

```bash
# Vider le cache DNS et réessayer
nslookup app.yourdomain.com
dig app.yourdomain.com
```

---

## Liste de contrôle pour la mise en production avec domaine et SSL

- [ ] Nom de domaine enregistré
- [ ] Enregistrement DNS A pointant vers 16.192.3.43
- [ ] DNS propagé (vérifié avec `nslookup`)
- [ ] Certificat SSL obtenu (Let's Encrypt ou acheté) et copié dans `~/managia-project/certificates/`
- [ ] `FRONTEND_BASE_URL` ajouté dans `fastApiProject/.env` du serveur, avec l'URL HTTPS
- [ ] `ALLOWED_ORIGINS` **et** `HTTPS_ENABLED=true` mis à jour dans `.github/workflows/deployment_prod.yml`
- [ ] `NEXT_PUBLIC_API_BASE_URL` mis à jour dans `docker-compose.yml` (service `reactapp`)
- [ ] `fastApiProject/scripts/prod-safety-check.sh`, `user_service.py` et `generate_signup_link.py` mis à jour
- [ ] `nginx/conf.d/default.conf` mis à jour (redirection HTTP, serveur HTTPS avec les en-têtes de sécurité et la CSP) dans le dépôt
- [ ] Volume `./certificates` monté dans `docker-compose.yml`
- [ ] Modifications poussées sur `prod` et déploiement réussi (conteneurs recréés)
- [ ] HTTPS fonctionnel : `curl https://app.yourdomain.com/api/health`
- [ ] Les quatre en-têtes de sécurité présents en HTTPS
- [ ] Connexion testée avec les quatre rôles (le cookie est maintenant `Secure`)
- [ ] Renouvellement automatique vérifié (`sudo certbot renew --dry-run`)
- [ ] `.env` local rétabli avec les URL localhost

---

## Commandes de référence rapide

```bash
# Connexion SSH à la production
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

# Tester le point de terminaison HTTPS
curl -I https://app.yourdomain.com/api/health

# Vérifier la date d'expiration du certificat
echo | openssl s_client -servername app.yourdomain.com -connect app.yourdomain.com:443 2>/dev/null | openssl x509 -noout -dates

# Suivre les journaux
docker logs -f nginx

# Recharger nginx (sans interruption de service)
docker exec nginx nginx -s reload

# Redémarrage complet
docker compose restart nginx
```

---

## Ressources

- **Let's Encrypt** : https://letsencrypt.org/
- **Certbot** : https://certbot.eff.org/
- **Nginx SSL** : https://nginx.org/en/docs/http/ngx_http_ssl_module.html
- **Mozilla SSL Config** : https://ssl-config.mozilla.org/

---

**Statut** : Prêt à être déployé avec domaine et SSL dès que disponible
**Dernière mise à jour** : 25 novembre 2026
