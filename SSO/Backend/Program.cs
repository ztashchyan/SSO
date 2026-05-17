using SSOAnomalyWrapper.Services;

var builder = WebApplication.CreateBuilder(args);

// ── Register services ─────────────────────────────────────────────────────────
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// HttpClient for calling the Python ML service
builder.Services.AddHttpClient<AnomalyDetectionService>(client =>
{
    client.Timeout = TimeSpan.FromSeconds(10); // Don't wait more than 10s for Python
});

// HttpClient for IP geolocation
builder.Services.AddHttpClient<GeoLocationService>(client =>
{
    client.Timeout = TimeSpan.FromSeconds(5);
});

// Register GeoLocationService so it can be injected
builder.Services.AddScoped<GeoLocationService>();

// ── Build app ─────────────────────────────────────────────────────────────────
var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();

app.Run();
