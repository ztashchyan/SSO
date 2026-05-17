namespace SSOAnomalyWrapper.Models;

/// <summary>
/// The exact JSON response your server returns to the SSO backend
/// </summary>
public class EvaluationResponse
{
    public bool   Allow      { get; set; }
    public double Confidence { get; set; }
    public string Reason     { get; set; } = string.Empty;
}
