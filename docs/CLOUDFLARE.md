# Run Zabum guest chat on a Cloudflare subdomain

The guest service only offers general chat. The browser retains up to four previous exchanges for context and clears the thread on reload. The service sends chat messages to the configured Ollama instance and has no access to the personal workspace database or upload routes. It allows one inference at a time and up to ten calls per minute across the service. These limits help a small demo handle load, but a public service can still be tied up by visitors.

1. Add your domain to Cloudflare. If it is registered elsewhere, follow the dashboard instructions for updating its nameservers. [Cloudflare domain setup](https://developers.cloudflare.com/fundamentals/manage-domains/add-site/).
2. On the machine that will host the backend, start Ollama and run `ollama pull llama3.2`. Leave its HTTP API listening on loopback. Zabum calls it from the backend. Visitors need only a browser. [Ollama local setup](https://docs.ollama.com/faq).
3. From the repository root, using your Python virtual environment, install the core dependencies and a WSGI server. Replace `ai.example.com` with your real subdomain.

   ```sh
   pip install -r backend/requirements-core.txt gunicorn
   ZABUM_PUBLIC_ORIGIN=https://ai.example.com gunicorn \
     --chdir backend --bind 127.0.0.1:5002 --workers 1 \
     --threads 4 --timeout 90 public_app:app
   ```

4. In Cloudflare, open **Networking → Tunnels**. Create or select a tunnel and install its connector on the backend machine using the command shown in the dashboard. Keep its token out of Git.
5. Under the tunnel's **Routes**, choose **Add route → Published application**. Enter `ai` in **Subdomain**, select your domain, and set the **Service** to `http://127.0.0.1:5002`. Cloudflare creates the DNS record. Leave the origin Host header override blank so the application receives the public hostname. [Cloudflare Tunnel setup](https://developers.cloudflare.com/tunnel/get-started/).
6. Visit the HTTPS subdomain from another device and send a test message. The host and origin must match `ZABUM_PUBLIC_ORIGIN`. If the site is for invited users, add a Cloudflare Access policy. [Cloudflare Access for self-hosted apps](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/).

Keep Ollama, the guest service, and the tunnel connector running. A sleeping or offline host cannot reply. Cloudflare supplies the hostname and tunnel. Inference runs on your host, so a separately rented machine would have its own cost.

Use the full personal workspace locally on port 5001. Route only port 5002 through the tunnel.
