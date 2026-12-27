// Use the installed Google CLI SDK. Never ask for credentials or onboard a project.
import { pathToFileURL } from "node:url";

try {
  const { getOauthClient, AuthType, CodeAssistServer } =
    await import(pathToFileURL(process.argv[2]).href);
  const client = await getOauthClient(AuthType.LOGIN_WITH_GOOGLE, {
    getProxy: () => process.env.HTTPS_PROXY || process.env.https_proxy,
    isBrowserLaunchSuppressed: () => true,
    isInteractive: () => false,
  });
  const configured = process.env.GOOGLE_CLOUD_PROJECT || process.env.GOOGLE_CLOUD_PROJECT_ID;
  const server = new CodeAssistServer(client, configured);
  const profile = await server.loadCodeAssist({
    cloudaicompanionProject: configured,
    metadata: {ideType: "IDE_UNSPECIFIED", platform: "PLATFORM_UNSPECIFIED",
               pluginType: "GEMINI", duetProject: configured},
  });
  const project = profile.cloudaicompanionProject || configured;
  if (!profile.currentTier || !project) throw new Error();
  const { buckets } = await server.retrieveUserQuota({project});
  const filtered = (buckets ?? []).map(({modelId, remainingFraction, resetTime}) =>
      ({modelId, remainingFraction, resetTime}));
  process.stdout.write(JSON.stringify({buckets: filtered}) + "\n");
} catch {
  process.exitCode = 1;
}
