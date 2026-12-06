"""Curated, studio-approved code patterns. The agent adapts these instead of inventing from scratch,
which makes output more consistent and reviewable. Extend this with your studio's own conventions."""
# Template strings are keyed by normalized engine name and reusable pattern name.

TEMPLATES = {
    ("unity", "object_pool"): '''using System.Collections.Generic;
// Import Unity MonoBehaviour and engine types.
using UnityEngine;

/// <summary>Reuses GameObjects instead of Instantiate/Destroy to avoid GC spikes.</summary>
public class ObjectPool : MonoBehaviour
{
    // Store the prefab assigned by the designer.
    [SerializeField] private GameObject prefab;
    // Store how many instances to pre-create.
    [SerializeField] private int initialSize = 20;
    // Hold inactive reusable instances in a queue.
    private readonly Queue<GameObject> pool = new Queue<GameObject>();

    // Pre-fill the pool before the first frame.
    private void Awake()
    {
        for (int i = 0; i < initialSize; i++) pool.Enqueue(CreateInstance());
    }

    // Create and deactivate one instance.
    private GameObject CreateInstance()
    {
        var go = Instantiate(prefab, transform);
        go.SetActive(false);
        return go;
    }

    // Get an inactive instance or create a new one when the pool is empty.
    public GameObject Get(Vector3 position, Quaternion rotation)
    {
        var go = pool.Count > 0 ? pool.Dequeue() : CreateInstance();
        go.transform.SetPositionAndRotation(position, rotation);
        go.SetActive(true);
        return go;
    }

    // Deactivate and return an instance to the pool.
    public void Release(GameObject go)
    {
        go.SetActive(false);
        pool.Enqueue(go);
    }
}
''',
    ("unity", "state_machine"): '''using UnityEngine;

// State implementations must provide enter, per-frame update, and exit behavior.
public interface IState { void Enter(); void Tick(float dt); void Exit(); }

/// <summary>Minimal finite state machine for AI or player states.</summary>
public class StateMachine
{
    // Expose the currently active state without allowing external assignment.
    public IState Current { get; private set; }

    // Exit the old state and enter the next state.
    public void ChangeState(IState next)
    {
        if (next == Current) return;
        Current?.Exit();
        Current = next;
        Current?.Enter();
    }

    // Forward fixed or per-frame timing to the active state.
    public void Tick(float dt) => Current?.Tick(dt);
}
''',
    ("unity", "singleton"): '''using UnityEngine;

/// <summary>Scene-persistent manager. Use sparingly; prefer dependency injection for testability.</summary>
public class GameManager : MonoBehaviour
{
    // Expose one global instance for compatibility with existing code.
    public static GameManager Instance { get; private set; }

    // Keep exactly one instance and move it across scenes.
    private void Awake()
    {
        if (Instance != null && Instance != this) { Destroy(gameObject); return; }
        Instance = this;
        DontDestroyOnLoad(gameObject);
    }
}
''',
    ("unity", "character_controller"): '''using UnityEngine;

// Require the Unity CharacterController component on the player object.
[RequireComponent(typeof(CharacterController))]
public class PlayerMovement : MonoBehaviour
{
    // Designer-tunable movement parameters.
    [SerializeField] private float moveSpeed = 6f;
    [SerializeField] private float jumpHeight = 1.5f;
    [SerializeField] private float gravity = -19.62f;
    // Cache the controller and vertical velocity for Update.
    private CharacterController controller;
    private Vector3 velocity;

    // Cache the CharacterController once instead of every frame.
    private void Awake() => controller = GetComponent<CharacterController>();

    // Read input and apply movement each frame.
    private void Update()
    {
        // Read ground state and keep a downward force when grounded.
        bool grounded = controller.isGrounded;
        if (grounded && velocity.y < 0f) velocity.y = -2f;

        // Convert horizontal and vertical input into world movement.
        var input = new Vector3(Input.GetAxis("Horizontal"), 0f, Input.GetAxis("Vertical"));
        controller.Move(transform.TransformDirection(input) * moveSpeed * Time.deltaTime);

        // Apply an impulse when grounded and Jump is pressed.
        if (grounded && Input.GetButtonDown("Jump"))
            velocity.y = Mathf.Sqrt(jumpHeight * -2f * gravity);

        // Integrate gravity and apply vertical movement frame-independently.
        velocity.y += gravity * Time.deltaTime;
        controller.Move(velocity * Time.deltaTime);
    }
}
''',
    ("unreal", "actor_component"): '''// HealthComponent.h
// Prevent this header from being included more than once.
#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "HealthComponent.generated.h"

// Broadcast death to Blueprint and C++ listeners.
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnDeath, AActor*, DeadActor);

UCLASS(ClassGroup=(Custom), meta=(BlueprintSpawnableComponent))
class UHealthComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    // Constructor initializes Unreal component defaults.
    UHealthComponent();
    // ApplyDamage is callable from Blueprint.
    UFUNCTION(BlueprintCallable) void ApplyDamage(float Amount);
    // OnDeath is assignable from Blueprint.
    UPROPERTY(BlueprintAssignable) FOnDeath OnDeath;
protected:
    // BeginPlay runs after the component starts in the world.
    virtual void BeginPlay() override;
    // Maximum health is editable in the Unreal editor.
    UPROPERTY(EditAnywhere, Category="Health") float MaxHealth = 100.f;
    // Current health is visible but not directly editable.
    UPROPERTY(VisibleAnywhere, Category="Health") float CurrentHealth = 0.f;
};
''',
    ("godot", "state_machine"): '''extends Node
class_name StateMachine

// Designer can select the initial state node.
@export var initial_state: NodePath
// Current references the active state node.
var current: Node

// Enter the initial state after the scene is ready.
func _ready() -> void:
    current = get_node(initial_state)
    current.enter()

// Transition to another state unless it is already active.
func change_state(next: Node) -> void:
    if next == current:
        return
    current.exit()
    current = next
    current.enter()

// Forward physics timing to the active state every physics frame.
func _physics_process(delta: float) -> void:
    current.physics_update(delta)
''',
}


def list_templates() -> list:
    # Convert template keys into engine/pattern labels for model and CLI output.
    return [f"{engine}/{name}" for engine, name in TEMPLATES]


def get_template(engine: str, pattern: str):
    # Normalize input case and return the matching template or None.
    return TEMPLATES.get((engine.lower(), pattern.lower()))
