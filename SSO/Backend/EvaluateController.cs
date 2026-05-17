using Microsoft.AspNetCore.Mvc;
using SSOAnomalyWrapper.Models;
using SSOAnomalyWrapper.Services;

namespace SSOAnomalyWrapper.Controllers;

/// <summary>
/// Exposes POST /evaluate — the single endpoint the SSO backend calls.
/// </summary>
[ApiController]
[Route("[controller]")]
public class EvaluateController : ControllerBase
{
    private readonly AnomalyDetectionService _anomalyService;
    private readonly ILogger<EvaluateController> _logger;

    public EvaluateController(
        AnomalyDetectionService anomalyService,
        ILogger<EvaluateController> logger)
    {
        _anomalyService = anomalyService;
        _logger         = logger;
    }

    /// <summary>
    /// Evaluates a login attempt and returns allow/block decision.
    ///
    /// POST /evaluate
    /// {
    ///     "userId":         123,
    ///     "email":          "alice@test.com",
    ///     "serviceId":      2,
    ///     "ipAddress":      "192.168.1.1",
    ///     "userAgent":      "Mozilla/5.0 ...",
    ///     "acceptLanguage": "en-US,en;q=0.9",
    ///     "timestamp":      "2026-05-15T10:30:00Z"
    /// }
    /// </summary>
    [HttpPost]
    public async Task<ActionResult<EvaluationResponse>> Evaluate([FromBody] LoginRequest request)
    {
        if (request == null)
            return BadRequest("Request body is required.");

        _logger.LogInformation(
            "Received evaluation request for user {UserId} from IP {IP}",
            request.UserId, request.IpAddress
        );

        var result = await _anomalyService.EvaluateAsync(request);

        _logger.LogInformation(
            "Decision for user {UserId}: Allow={Allow}, Confidence={Confidence}, Reason={Reason}",
            request.UserId, result.Allow, result.Confidence, result.Reason
        );

        return Ok(result);
    }
}
