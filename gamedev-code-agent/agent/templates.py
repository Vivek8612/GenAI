"""Curated, studio-approved code patterns. The agent adapts these instead of inventing from scratch,
which makes output more consistent and reviewable. Extend this with your studio's own conventions."""

TEMPLATES = {
    ("unity", "object_pool"): '''using System.Collections.Generic;
using UnityEngine;

/// <summary>Reuses GameObjects instead of Instantiate/Destroy to avoid GC spikes.</summary>
public class ObjectPool : MonoBehaviour
{
    [SerializeField] private GameObject prefab;
    [SerializeField] private int initialSize = 20;
    private readonly Queue<GameObject> pool = new Queue<GameObject>();

    private void Awake()
    {
        for (int i = 0; i < initialSize; i++) pool.Enqueue(CreateInstance());
    }

    private GameObject CreateInstance()
    {
        var go = Instantiate(prefab, transform);
        go.SetActive(false);
        return go;
    }

    public GameObject Get(Vector3 position, Quaternion rotation)
    {
        var go = pool.Count > 0 ? pool.Dequeue() : CreateInstance();
        go.transform.SetPositionAndRotation(position, rotation);
        go.SetActive(true);
        return go;
    }

    public void Release(GameObject go)
    {
        go.SetActive(false);
        pool.Enqueue(go);
    }
}
''',
    ("unity", "state_machine"): '''using UnityEngine;

public interface IState { void Enter(); void Tick(float dt); void Exit(); }

/// <summary>Minimal finite state machine for AI or player states.</summary>
public class StateMachine
{
    public IState Current { get; private set; }

    public void ChangeState(IState next)
    {
        if (next == Current) return;
        Current?.Exit();
        Current = next;
        Current?.Enter();
    }

    public void Tick(float dt) => Current?.Tick(dt);
}
''',
    ("unity", "singleton"): '''using UnityEngine;

/// <summary>Scene-persistent manager. Use sparingly; prefer dependency injection for testability.</summary>
public class GameManager : MonoBehaviour
{
    public static GameManager Instance { get; private set; }

    private void Awake()
    {
        if (Instance != null && Instance != this) { Destroy(gameObject); return; }
        Instance = this;
        DontDestroyOnLoad(gameObject);
    }
}
''',
    ("unity", "character_controller"): '''using UnityEngine;

[RequireComponent(typeof(CharacterController))]
public class PlayerMovement : MonoBehaviour
{
    [SerializeField] private float moveSpeed = 6f;
    [SerializeField] private float jumpHeight = 1.5f;
    [SerializeField] private float gravity = -19.62f;
    private CharacterController controller;
    private Vector3 velocity;

    private void Awake() => controller = GetComponent<CharacterController>();

    private void Update()
    {
        bool grounded = controller.isGrounded;
        if (grounded && velocity.y < 0f) velocity.y = -2f;

        var input = new Vector3(Input.GetAxis("Horizontal"), 0f, Input.GetAxis("Vertical"));
        controller.Move(transform.TransformDirection(input) * moveSpeed * Time.deltaTime);

        if (grounded && Input.GetButtonDown("Jump"))
            velocity.y = Mathf.Sqrt(jumpHeight * -2f * gravity);

        velocity.y += gravity * Time.deltaTime;
        controller.Move(velocity * Time.deltaTime);
    }
}
''',
    ("unreal", "actor_component"): '''// HealthComponent.h
#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "HealthComponent.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnDeath, AActor*, DeadActor);

UCLASS(ClassGroup=(Custom), meta=(BlueprintSpawnableComponent))
class UHealthComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UHealthComponent();
    UFUNCTION(BlueprintCallable) void ApplyDamage(float Amount);
    UPROPERTY(BlueprintAssignable) FOnDeath OnDeath;
protected:
    virtual void BeginPlay() override;
    UPROPERTY(EditAnywhere, Category="Health") float MaxHealth = 100.f;
    UPROPERTY(VisibleAnywhere, Category="Health") float CurrentHealth = 0.f;
};
''',
    ("godot", "state_machine"): '''extends Node
class_name StateMachine

@export var initial_state: NodePath
var current: Node

func _ready() -> void:
    current = get_node(initial_state)
    current.enter()

func change_state(next: Node) -> void:
    if next == current:
        return
    current.exit()
    current = next
    current.enter()

func _physics_process(delta: float) -> void:
    current.physics_update(delta)
''',
}


def list_templates() -> list:
    return [f"{engine}/{name}" for engine, name in TEMPLATES]


def get_template(engine: str, pattern: str):
    return TEMPLATES.get((engine.lower(), pattern.lower()))
