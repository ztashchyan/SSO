namespace SSOAnomalyWrapper.Models;

/// <summary>
/// The exact JSON payload the SSO backend sends to POST /evaluate
/// </summary>
public class LoginRequest
{
    public int    UserId         { get; set; }
    public string Email          { get; set; } = string.Empty;
    public int    ServiceId      { get; set; }
    public string IpAddress      { get; set; } = string.Empty;
    public string UserAgent      { get; set; } = string.Empty;
    public string AcceptLanguage { get; set; } = string.Empty;
    public DateTime Timestamp    { get; set; }
}
