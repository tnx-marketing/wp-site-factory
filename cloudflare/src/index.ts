import { Container } from "@cloudflare/containers";

export class StudioContainer extends Container {
  defaultPort = 8765;
  sleepAfter = "30m";
  enableInternet = true;
}

export interface Env {
  STUDIO: DurableObjectNamespace<StudioContainer>;
  ANTHROPIC_API_KEY: string;
  STUDIO_PUBLISH_KEY: string;
  THAINEXUS_WP_BASIC_AUTH: string;
  BOOTYCENTER_WP_BASIC_AUTH: string;
  /** Optional JSON map of all site MCP auth keys for new clients */
  STUDIO_SITE_SECRETS?: string;
  R2_ACCOUNT_ID: string;
  R2_ACCESS_KEY_ID: string;
  R2_SECRET_ACCESS_KEY: string;
  R2_BUCKET: string;
}

function studioEnv(env: Env): Record<string, string> {
  const out: Record<string, string> = {
    STUDIO_PUBLIC_URL: "https://studio.notifao.com",
    STUDIO_HOSTNAME: "studio.notifao.com",
    STUDIO_REQUIRE_APPROVAL: "1",
    STUDIO_HOST: "0.0.0.0",
    STUDIO_PORT: "8765",
    ANTHROPIC_API_KEY: env.ANTHROPIC_API_KEY ?? "",
    STUDIO_PUBLISH_KEY: env.STUDIO_PUBLISH_KEY ?? "",
    THAINEXUS_WP_BASIC_AUTH: env.THAINEXUS_WP_BASIC_AUTH ?? "",
    BOOTYCENTER_WP_BASIC_AUTH: env.BOOTYCENTER_WP_BASIC_AUTH ?? "",
    R2_ACCOUNT_ID: env.R2_ACCOUNT_ID ?? "",
    R2_ACCESS_KEY_ID: env.R2_ACCESS_KEY_ID ?? "",
    R2_SECRET_ACCESS_KEY: env.R2_SECRET_ACCESS_KEY ?? "",
    R2_BUCKET: env.R2_BUCKET ?? "",
  };
  if (env.STUDIO_SITE_SECRETS) {
    out.STUDIO_SITE_SECRETS = env.STUDIO_SITE_SECRETS;
  }
  return out;
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const container = env.STUDIO.getByName("production");
    await container.startAndWaitForPorts({
      startOptions: { envVars: studioEnv(env) },
      cancellationOptions: { portReadyTimeoutMS: 120_000 },
    });
    return container.fetch(request);
  },
};
