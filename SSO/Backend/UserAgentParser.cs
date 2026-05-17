namespace SSOAnomalyWrapper.Services;

/// <summary>
/// Parses the User-Agent string into OS and browser name.
/// Your Python features.py needs these as plain strings like
/// "Windows", "Chrome" — not the raw User-Agent.
/// </summary>
public static class UserAgentParser
{
    public static string ParseOS(string userAgent)
    {
        if (string.IsNullOrEmpty(userAgent))
            return "Unknown";

        // Order matters — check mobile OS before desktop
        if (userAgent.Contains("iPhone") || userAgent.Contains("iPad"))
            return "iOS";
        if (userAgent.Contains("Android"))
            return "Android";
        if (userAgent.Contains("Windows"))
            return "Windows";
        if (userAgent.Contains("Mac OS") || userAgent.Contains("Macintosh"))
            return "Mac";
        if (userAgent.Contains("Linux"))
            return "Linux";

        return "Unknown";
    }

    public static string ParseBrowser(string userAgent)
    {
        if (string.IsNullOrEmpty(userAgent))
            return "Unknown";

        // Order matters — Edge contains "Chrome", so check Edge first
        if (userAgent.Contains("Edg/") || userAgent.Contains("Edge/"))
            return "Edge";
        if (userAgent.Contains("Chrome"))
            return "Chrome";
        if (userAgent.Contains("Firefox"))
            return "Firefox";
        if (userAgent.Contains("Safari"))
            return "Safari";

        return "Unknown";
    }
}
