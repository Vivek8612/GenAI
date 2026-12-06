using UnityEngine;

public class Weapon : MonoBehaviour
{
    [SerializeField] private GameObject bulletPrefab;
    [SerializeField] private Transform muzzle;

    private void Update()
    {
        if (Input.GetButtonDown("Fire1"))
            Instantiate(bulletPrefab, muzzle.position, muzzle.rotation);
    }
}
