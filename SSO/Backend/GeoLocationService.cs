namespace SSOAnomalyWrapper.Services;

/// <summary>
/// Gets country and city from an IP address.
///
/// For now this uses ip-api.com which is free and needs no API key.
/// It allows 45 requests per minute on the free tier.
///
/// For production, replace with MaxMind GeoLite2 (offline database,
/// no rate limits, more accurate):
///     Install-Package MaxMind.GeoIP2
///     Download GeoLite2-City.mmdb from maxmind.com
/// </summary>
public class GeoLocationService
{
    private readonly HttpClient _httpClient;

    public GeoLocationService(HttpClient httpClient)
    {
        _httpClient = httpClient;
    }

    public async Task<(string? Country, string? City)> GetLocationAsync(string ipAddress)
    {
        // Private/loopback IPs have no meaningful geolocation — send null so the
        // ML model skips country-based checks rather than treating "Local" as a
        // country and triggering impossible-travel against a real country profile.
        if (IsPrivateIp(ipAddress))
            return (null, null);

        try
        {
            // Free API — returns JSON with country and city
            var response = await _httpClient.GetFromJsonAsync<IpApiResponse>(
                $"http://ip-api.com/json/{ipAddress}?fields=country,city,status"
            );

            if (response?.Status == "success")
                return (response.Country, response.City);
        }
        catch
        {
            // If geolocation fails, don't crash — return null so ML skips checks
        }

        return (null, null);
    }


//check a anum private ip hascneneri grouperi hamar
    private static bool IsPrivateIp(string ip)
    {
        if (string.IsNullOrEmpty(ip)) return true;
        return ip.StartsWith("192.168.") ||
               ip.StartsWith("10.")      ||
               ip.StartsWith("172.")     ||
               ip == "127.0.0.1"         ||
               ip == "::1";
    }

    // Internal model for ip-api.com response
    private class IpApiResponse
    {
        public string? Status  { get; set; }
        public string? Country { get; set; }
        public string? City    { get; set; }
    }
}
