namespace SSOAnomalyWrapper.Models;

// JSON payload SSO backend sends to POST /evaluate
public class LoginRequest
{
    public int    UserId         { get; set; }
    public string Email          { get; set; } = string.Empty;
    public int    ServiceId      { get; set; }
    public string IpAddress      { get; set; } = string.Empty;
    public string UserAgent      { get; set; } = string.Empty;
    public string AcceptLanguage { get; set; } = string.Empty;
    public DateTime Timestamp    { get; set; }
    public bool     LoginSuccess { get; set; } = true;
}
