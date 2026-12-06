using UnityEngine;

public class Bullet : MonoBehaviour
{
    [SerializeField] private float speed = 30f;
    [SerializeField] private float lifetime = 2f;

    private void OnEnable() => Invoke(nameof(Expire), lifetime);

    private void Update() => transform.Translate(Vector3.forward * speed * Time.deltaTime);

    private void Expire() => Destroy(gameObject);   // TODO: return to pool instead
}
