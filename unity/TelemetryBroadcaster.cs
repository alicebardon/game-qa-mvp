using UnityEngine;
using System.Net.Sockets;
using System.Text;

/// <summary>
/// Drop this component onto the player GameObject.
/// It broadcasts position + velocity over UDP at 30Hz so the Python agent
/// can read the telemetry without any engine-side integration beyond this file.
///
/// Inspector fields:
///   Port      — UDP port (default 9876, match agent --port)
///   SendRate  — Hz (default 30)
/// </summary>
public class TelemetryBroadcaster : MonoBehaviour
{
    [Header("Network")]
    public int   Port     = 9876;
    public float SendRate = 30f;

    [Header("Debug")]
    public bool LogToConsole = false;

    private UdpClient          _udp;
    private CharacterController _cc;
    private float              _floorY;
    private float              _lastYaw;

    void Start()
    {
        _udp = new UdpClient();
        _cc  = GetComponent<CharacterController>();

        if (_cc == null)
            Debug.LogWarning("[TelemetryBroadcaster] No CharacterController found. Velocity will be zero.");

        InvokeRepeating(nameof(SendTelemetry), 0f, 1f / SendRate);
    }

    void SendTelemetry()
    {
        var p   = transform.position;
        var vel = _cc != null ? _cc.velocity.magnitude : 0f;
        var yaw = transform.eulerAngles.y;

        // Track floor_y: update whenever grounded
        if (_cc != null && _cc.isGrounded)
            _floorY = p.y;

        var json = $"{{" +
                   $"\"x\":{p.x:F3}," +
                   $"\"y\":{p.y:F3}," +
                   $"\"z\":{p.z:F3}," +
                   $"\"vel\":{vel:F3}," +
                   $"\"floor_y\":{_floorY:F3}," +
                   $"\"yaw\":{yaw:F1}" +
                   $"}}";

        var bytes = Encoding.UTF8.GetBytes(json);

        try
        {
            _udp.Send(bytes, bytes.Length, "127.0.0.1", Port);
        }
        catch (System.Exception e)
        {
            Debug.LogWarning($"[TelemetryBroadcaster] Send failed: {e.Message}");
        }

        if (LogToConsole)
            Debug.Log($"[Telemetry] {json}");
    }

    void OnDestroy()
    {
        _udp?.Close();
    }
}
