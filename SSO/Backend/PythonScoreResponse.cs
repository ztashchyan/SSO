namespace SSOAnomalyWrapper.Models;

/// <summary>
/// The JSON your Python FastAPI returns back to C#
/// Matches the response from POST /score-login in main.py
/// </summary>
public class PythonScoreResponse
{
    public string user_id             { get; set; } = string.Empty;
    public int    login_event_id      { get; set; }
    public string decision            { get; set; } = string.Empty; // "allow", "mfa", "block"
    public string reason              { get; set; } = string.Empty;
    public double risk_score          { get; set; }
    public bool   hard_rule_triggered { get; set; }
    public string model_status        { get; set; } = string.Empty; // "active" or "collecting"
    public int?   events_remaining    { get; set; }
}
