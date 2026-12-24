using DotNet.Testcontainers.Containers;

namespace SqlArtisan.IntegrationTests.Infrastructure;

/// <summary>Starts a fixture's container, reporting its exit code and logs when it does not come
/// up: the fixture deletes the container on disposal, and the cause goes with it.</summary>
internal static class ContainerStartup
{
    private static readonly TimeSpan CollectTimeout = TimeSpan.FromSeconds(10);

    public static async Task StartOrReportAsync(this IContainer container)
    {
        try
        {
            await container.StartAsync();
        }
        catch (Exception ex)
        {
            string exitCode = await CollectAsync(
                async ct => (await container.GetExitCodeAsync(ct)).ToString());
            string logs = await CollectAsync(
                async ct =>
                {
                    (string stdout, string stderr) = await container.GetLogsAsync(ct: ct);
                    return $"--- stdout ---\n{stdout}\n--- stderr ---\n{stderr}";
                });

            // Not in the exception: xUnit repeats a fixture's message for every test in the class.
            Console.WriteLine(
                $"Container {container.Image.FullName} failed to start: {ex.Message}\n"
                    + $"Exit code: {exitCode}\n{logs}");
            throw;
        }
    }

    // The exit code call waits for the container to exit, so one still running needs the timeout;
    // a failure here must not replace the startup exception.
    private static async Task<string> CollectAsync(Func<CancellationToken, Task<string>> collect)
    {
        using CancellationTokenSource timeout = new(CollectTimeout);
        try
        {
            return await collect(timeout.Token);
        }
        catch (Exception ex)
        {
            return $"unavailable ({ex.GetType().Name}: {ex.Message})";
        }
    }
}
