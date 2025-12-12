import React from "react";
import { Bar } from "react-chartjs-2";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
} from "chart.js";

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend
);

const BarChart = ({ data, options = {}, title }) => {
  // Validation des données
  const isValidData = data && 
                     typeof data === 'object' && 
                     Array.isArray(data.labels) && 
                     Array.isArray(data.datasets) && 
                     data.datasets.length > 0 &&
                     data.datasets.every(dataset => 
                       dataset && 
                       typeof dataset === 'object' && 
                       Array.isArray(dataset.data)
                     );

  // Ensure all data values are numbers
  let chartData = isValidData ? {...data} : {
    labels: [],
    datasets: []
  };

  if (isValidData) {
    chartData = {
      ...data,
      datasets: data.datasets.map(dataset => ({
        ...dataset,
        data: dataset.data.map(value => typeof value === 'number' ? value : 0)
      }))
    };
  }

  const defaultOptions = {
    responsive: true,
    maintainAspectRatio: false,
    layout: {
      padding: 10,
    },
    plugins: {
      legend: {
        position: "top",
        labels: {
          font: { size: 13, weight: "500" },
          color: "#444",
        },
      },
      title: {
        display: Boolean(title),
        text: title,
        font: {
          size: 18,
          weight: "bold",
        },
        color: "#222",
        padding: { top: 10, bottom: 20 },
      },
      tooltip: {
        backgroundColor: "rgba(0,0,0,0.7)",
        titleFont: { size: 14, weight: "bold" },
        bodyFont: { size: 12 },
        padding: 10,
        cornerRadius: 8,
      },
    },
    scales: {
      x: {
        grid: {
          display: false,
        },
        ticks: {
          font: {
            size: 12,
          },
          color: "#333",
        },
      },
      y: {
        beginAtZero: true,
        ticks: {
          font: {
            size: 12,
          },
          color: "#333",
        },
        grid: {
          color: "rgba(0,0,0,0.08)",
        },
      },
    },
    animation: {
      duration: 800,
      easing: "easeOutQuart",
    },
  };

  // Fusion propre entre options utilisateur et options par défaut
  const mergedOptions = {
    ...defaultOptions,
    ...options,
    plugins: {
      ...defaultOptions.plugins,
      ...options.plugins,
    },
    scales: {
      ...defaultOptions.scales,
      ...options.scales,
    },
  };

  return (
    <div style={{ width: "100%", height: "350px" }}>
      <Bar data={chartData} options={mergedOptions} />
    </div>
  );
};

export default BarChart;
