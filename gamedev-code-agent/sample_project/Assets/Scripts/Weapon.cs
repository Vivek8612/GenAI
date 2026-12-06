// Use Unity engine types and lifecycle functions.
using UnityEngine;

// Weapon creates a bullet prefab each time the configured fire action is pressed.
public class Weapon : MonoBehaviour
{
    // Assign the bullet prefab in the Inspector.
    [SerializeField] private GameObject bulletPrefab;
    // Assign the transform that marks where bullets should be spawned.
    [SerializeField] private Transform muzzle;

    // Update runs once per rendered frame.
    private void Update()
    {
        // React only on a newly pressed Fire1 action.
        if (Input.GetButtonDown("Fire1"))
            // Spawn a bullet at the muzzle position and orientation.
            Instantiate(bulletPrefab, muzzle.position, muzzle.rotation);
    }
}
