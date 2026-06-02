namespace SSOAnomalyWrapper.Models;

/// JSON responsey vory talu a  SSO backendin
public class EvaluationResponse
{
    public bool   Allow      { get; set; }
    public double Confidence { get; set; }
    public string Reason     { get; set; } = string.Empty;
}
