using System.Net.Http.Json;
using SSOAnomalyWrapper.Models;

namespace SSOAnomalyWrapper.Services;

public class AnomalyDetectionService
{
    private readonly HttpClient        _httpClient;
    private readonly GeoLocationService _geoService;
    private readonly ILogger<AnomalyDetectionService> _logger;
    private const string PYTHON_URL = "http://localhost:8000/score-login";

    public AnomalyDetectionService(
        HttpClient httpClient,
        GeoLocationService geoService,
        ILogger<AnomalyDetectionService> logger)
    {
        _httpClient = httpClient;
        _geoService = geoService;
        _logger     = logger;
    }

    public async Task<EvaluationResponse> EvaluateAsync(LoginRequest request)
    {
        // Get country and city from IP
        var (country, city) = await _geoService.GetLocationAsync(request.IpAddress);

        // Parse OS and browser from User-Agent
        var os      = UserAgentParser.ParseOS(request.UserAgent);
        var browser = UserAgentParser.ParseBrowser(request.UserAgent);

        // Build Python request
        var pythonRequest = new PythonScoreRequest
        {
            user_id       = request.UserId.ToString(),
            ip            = request.IpAddress,
            country       = country,
            city          = city,
            os            = os,
            browser       = browser,
            login_success = true,
            auth_method   = "password",
        };

        _logger.LogInformation(
            "Scoring login for user {UserId} from {Country}/{City} on {Browser}/{OS}",
            request.UserId, country, city, browser, os
        );

        // Call Python ML service
        PythonScoreResponse? pythonResponse;
        try
        {
            var httpResponse = await _httpClient.PostAsJsonAsync(PYTHON_URL, pythonRequest);
            httpResponse.EnsureSuccessStatusCode();
            pythonResponse = await httpResponse.Content.ReadFromJsonAsync<PythonScoreResponse>();
        }
        catch (Exception ex)
        {
            // Python is down — fail open (allow) and log
            _logger.LogError(ex, "Python ML service unavailable for user {UserId}", request.UserId);
            return new EvaluationResponse
            {
                Allow      = true,
                Confidence = 0.5,
                Reason     = "ML service unavailable — defaulting to allow"
            };
        }

        if (pythonResponse == null)
            return new EvaluationResponse { Allow = true, Confidence = 0.5, Reason = "Empty ML response" };

        // Translate Python response → SSO response
        return pythonResponse.decision switch
        {
            "allow" => new EvaluationResponse
            {
                Allow      = true,
                Confidence = 1.0 - pythonResponse.risk_score,
                Reason     = pythonResponse.reason
            },
            "block" => new EvaluationResponse
            {
                Allow      = false,
                Confidence = pythonResponse.risk_score,
                Reason     = pythonResponse.reason
            },
            _ => new EvaluationResponse
            {
                Allow      = true,
                Confidence = 0.5,
                Reason     = pythonResponse.reason
            }
        };
    }
}