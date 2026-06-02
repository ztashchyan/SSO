namespace SSOAnomalyWrapper.Models;

/// <summary>
/// The JSON your C# wrapper sends to the Python FastAPI service
/// (POST http://localhost:8000/score-login)
/// This matches exactly what your Python main.py expects.
/// </summary>
public class PythonScoreRequest
{
    public string  user_id       { get; set; } = string.Empty;
    public string? ip            { get; set; }
    public string? country       { get; set; }
    public string? city          { get; set; }
    public string? os            { get; set; }
    public string? browser       { get; set; }
    public string? device        { get; set; }
    public bool    login_success { get; set; } = true;
    public string? auth_method   { get; set; }
}
