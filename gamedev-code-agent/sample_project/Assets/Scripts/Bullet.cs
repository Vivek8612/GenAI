// Use Unity engine types and lifecycle functions.
using UnityEngine;

// Bullet moves forward and destroys itself after a configured lifetime.
public class Bullet : MonoBehaviour
{
    // Configure forward movement speed in the Inspector.
    [SerializeField] private float speed = 30f;
    // Configure how many seconds the bullet remains active.
    [SerializeField] private float lifetime = 2f;

    // Schedule expiration whenever this object becomes enabled.
    private void OnEnable() => Invoke(nameof(Expire), lifetime);

    // Move forward using frame-rate-independent time each frame.
    private void Update() => transform.Translate(Vector3.forward * speed * Time.deltaTime);

    // Destroy the bullet; this TODO is intentionally marked for pool conversion.
    private void Expire() => Destroy(gameObject);   // TODO: return to pool instead
}
